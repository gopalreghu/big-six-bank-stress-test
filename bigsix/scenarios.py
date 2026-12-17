"""Scenarios and the nine-quarter CET1 projection."""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

HORIZON = 9  # quarters, the usual supervisory stress-test horizon


@dataclass
class Scenario:
    name: str
    description: str
    unemployment_peak: float          # % reached at `peak_quarter`, held, then eased to `unemployment_end`
    peak_quarter: int
    hold_quarters: int
    unemployment_end: float
    house_price_drop: float           # peak-to-trough fall, e.g. 0.30
    house_price_quarters: int         # quarters over which the fall happens
    overnight_rate_end: float         # % reached after 3 quarters and held
    ppnr_haircut: float               # fall in pre-provision pre-tax earnings at full stress
    rwa_growth_per_quarter: float     # credit-quality migration inflates RWA during the first 4 quarters
    model_overlay_bps: float = 0.0    # added to the modelled PCL ratio while unemployment is rising or held


SCENARIOS = [
    Scenario("Baseline", "Unemployment, house prices and rates stay where they are.",
             unemployment_peak=np.nan, peak_quarter=1, hold_quarters=0, unemployment_end=np.nan,
             house_price_drop=0.0, house_price_quarters=1, overnight_rate_end=np.nan,
             ppnr_haircut=0.0, rwa_growth_per_quarter=0.0),
    Scenario("Severe recession", "Unemployment rises to 11% within a year and house prices fall 30%; "
             "the Bank of Canada cuts to 0.50%.",
             unemployment_peak=11.0, peak_quarter=4, hold_quarters=2, unemployment_end=9.5,
             house_price_drop=0.30, house_price_quarters=6, overnight_rate_end=0.50,
             ppnr_haircut=0.15, rwa_growth_per_quarter=0.015),
    Scenario("Stagflation", "Unemployment rises to 9%, house prices fall 20% and the policy rate "
             "rises by 3 points to fight inflation.",
             unemployment_peak=9.0, peak_quarter=4, hold_quarters=2, unemployment_end=8.0,
             house_price_drop=0.20, house_price_quarters=6, overnight_rate_end=np.nan,  # set from start + 3
             ppnr_haircut=0.10, rwa_growth_per_quarter=0.01),
    Scenario("Housing crash", "House prices fall 40% over six quarters (Toronto/Vancouver-style correction); "
             "unemployment rises to 8.5%; the Bank of Canada cuts to 1.00%.",
             unemployment_peak=8.5, peak_quarter=4, hold_quarters=2, unemployment_end=8.0,
             house_price_drop=0.40, house_price_quarters=6, overnight_rate_end=1.00,
             ppnr_haircut=0.10, rwa_growth_per_quarter=0.01),
]


def next_quarters(last, n):
    fy, q = int(last[2:6]), int(last[-1])
    out = []
    for _ in range(n):
        q += 1
        if q == 5:
            fy, q = fy + 1, 1
        out.append(f"FY{fy}Q{q}")
    return out


def macro_path(s, hist, start):
    """Quarterly levels for the horizon, plus the four-quarter changes the model uses."""
    quarters = next_quarters(start, HORIZON)
    ur0 = hist["unemployment"].dropna().iloc[-1]
    hpi0 = hist["hpi"].dropna().iloc[-1]
    rate0 = hist["overnight_rate"].dropna().iloc[-1]

    ur = []
    for i in range(1, HORIZON + 1):
        if np.isnan(s.unemployment_peak):
            ur.append(ur0)
        elif i <= s.peak_quarter:
            ur.append(ur0 + (s.unemployment_peak - ur0) * i / s.peak_quarter)
        elif i <= s.peak_quarter + s.hold_quarters:
            ur.append(s.unemployment_peak)
        else:
            k = i - s.peak_quarter - s.hold_quarters
            left = HORIZON - s.peak_quarter - s.hold_quarters
            ur.append(s.unemployment_peak + (s.unemployment_end - s.unemployment_peak) * k / left)

    step = (1 - s.house_price_drop) ** (1 / s.house_price_quarters)
    hpi = [hpi0 * step ** min(i, s.house_price_quarters) for i in range(1, HORIZON + 1)]

    rate_end = rate0 + 3.0 if s.name == "Stagflation" else s.overnight_rate_end
    if np.isnan(rate_end):
        rate_end = rate0
    rate = [rate0 + (rate_end - rate0) * min(i, 3) / 3 for i in range(1, HORIZON + 1)]

    path = pd.DataFrame({"unemployment": ur, "hpi": hpi, "overnight_rate": rate}, index=quarters)
    full = pd.concat([hist[["unemployment", "hpi", "overnight_rate"]].ffill(), path])
    full["d_unemployment_4q"] = full["unemployment"] - full["unemployment"].shift(4)
    full["hpi_growth_4q"] = 100 * (full["hpi"] / full["hpi"].shift(4) - 1)
    full["ifrs9"] = 1.0
    return full.loc[quarters]


@dataclass
class StartingPoint:
    quarter: str
    cet1_capital: float          # $ millions
    rwa: float                   # $ millions
    avg_loans: float             # $ millions
    ppnr_quarterly: float        # pre-provision pre-tax earnings, last-4-quarter average ($ millions)
    tax_rate: float
    common_dividends: float      # per quarter
    preferred_dividends: float   # per quarter
    notes: dict = field(default_factory=dict)


def project_capital(s, model, path, sp):
    """CET1_t = CET1_{t-1} + after-tax earnings - preferred dividends - common dividends.
    No buybacks. Common dividends are held flat, which is conservative (a bank under stress would cut them).
    """
    rows, cet1, rwa = [], sp.cet1_capital, sp.rwa
    stress_peak = s.peak_quarter + s.hold_quarters
    for i, (q, m) in enumerate(path.iterrows(), start=1):
        pcl_bps = model.predict(m.to_dict())
        if s.model_overlay_bps and i <= stress_peak:
            pcl_bps += s.model_overlay_bps
        pcl = pcl_bps / 10_000 / 4 * sp.avg_loans                  # loans held flat
        ramp = min(i, 4) / 4
        ppnr = sp.ppnr_quarterly * (1 - s.ppnr_haircut * ramp)
        pre_tax = ppnr - pcl
        after_tax = pre_tax * (1 - sp.tax_rate)
        cet1 = cet1 + after_tax - sp.preferred_dividends - sp.common_dividends
        if i <= 4:
            rwa = rwa * (1 + s.rwa_growth_per_quarter)
        rows.append({"quarter": q, **{k: round(float(m[k]), 3) for k in ("unemployment", "hpi",
                                                                         "overnight_rate",
                                                                         "d_unemployment_4q",
                                                                         "hpi_growth_4q")},
                     "pcl_ratio_bps": round(pcl_bps, 1), "pcl": round(pcl), "ppnr": round(ppnr),
                     "pre_tax_income": round(pre_tax),
                     "cet1_capital": round(cet1), "rwa": round(rwa), "cet1_ratio": cet1 / rwa})
    return pd.DataFrame(rows).set_index("quarter")


def constant_pcl_cet1_min(pcl_bps, sp, ppnr_haircut, rwa_growth):
    """Lowest CET1 ratio over the horizon if the PCL ratio sat at `pcl_bps` for all nine quarters."""
    cet1, rwa, low = sp.cet1_capital, sp.rwa, sp.cet1_capital / sp.rwa
    for i in range(1, HORIZON + 1):
        ppnr = sp.ppnr_quarterly * (1 - ppnr_haircut * min(i, 4) / 4)
        pcl = pcl_bps / 10_000 / 4 * sp.avg_loans
        cet1 += (ppnr - pcl) * (1 - sp.tax_rate) - sp.preferred_dividends - sp.common_dividends
        if i <= 4:
            rwa *= 1 + rwa_growth
        low = min(low, cet1 / rwa)
    return low


def reverse_stress(threshold, sp, ppnr_haircut, rwa_growth):
    """Sustained PCL ratio (bps) at which the CET1 ratio just touches `threshold` (bisection)."""
    lo, hi = 0.0, 5000.0
    if constant_pcl_cet1_min(lo, sp, ppnr_haircut, rwa_growth) < threshold:
        return 0.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if constant_pcl_cet1_min(mid, sp, ppnr_haircut, rwa_growth) >= threshold:
            lo = mid
        else:
            hi = mid
    return lo
