"""Same scenarios and rules for all six banks, then the ranking.

Per bank: fit its loss model (PCL ratio on 4q change in unemployment, 4q house price growth,
IFRS 9 dummy, Newey-West, no COVID quarters), add the 2008-09 overlay (average under-prediction
in the worst quarters, applied while unemployment is rising or at peak), project CET1 for nine
quarters per scenario, and reverse stress test for the loss rate that gets to 11%.
"""

from dataclasses import replace

import numpy as np
import pandas as pd

from .model import FEATURES, build_dataset, fit
from .scenarios import SCENARIOS, StartingPoint, macro_path, project_capital, reverse_stress

START = "FY2026Q3"                       # latest quarter with capital, earnings and balance sheet for all six
COVID = ("FY2020Q2", "FY2021Q4")
GFC_PEAK = ("FY2008Q4", "FY2009Q3")
OSFI_EXPECTATION = 0.110                 # 4.5% minimum + 2.5% conservation + 1.0% D-SIB + 3.0% DSB
PAYOUT = 0.50                            # dividends held at 50% of last year's earnings (top of the 40-50% targets)


def _order(fq):
    return int(fq[2:6]), int(fq[-1])


def _between(q, lo, hi):
    return _order(lo) <= _order(q) <= _order(hi)


def last_four(fq):
    fy, q = int(fq[2:6]), int(fq[-1])
    out = []
    for _ in range(4):
        out.append(f"FY{fy}Q{q}")
        q -= 1
        if q == 0:
            fy, q = fy - 1, 4
    return out[::-1]


def starting_point(panel, bank, start=START, payout=PAYOUT):
    b = panel[panel["bank"] == bank].set_index("fq")
    q4 = b.loc[last_four(start)]
    if q4[["ppnr", "pretax", "tax", "net_income"]].isna().any().any():
        raise ValueError(f"{bank}: missing earnings in {last_four(start)}")
    cap = b.loc[start]
    return StartingPoint(
        quarter=start, cet1_capital=float(cap["cet1_capital"]), rwa=float(cap["rwa"]),
        avg_loans=float(cap["avg_loans"]), ppnr_quarterly=float(q4["ppnr"].mean()),
        tax_rate=float(q4["tax"].sum() / q4["pretax"].sum()),
        common_dividends=float(payout * q4["net_income"].mean()), preferred_dividends=0.0,
        notes={"payout_assumption": payout, "reported_cet1_ratio_pct": float(cap["cet1_ratio_pct"])})


def fit_bank(panel, macro, bank, sample_start, end=START):
    b = panel[panel["bank"] == bank][["fq", "pcl_ratio"]].rename(columns={"fq": "fiscal_quarter"}).dropna()
    df = build_dataset(b, macro)
    df = df[[_between(q, sample_start, end) for q in df.index]]
    est = df[[not _between(q, *COVID) for q in df.index]]
    model = fit(est, FEATURES)
    resid = pd.Series(model.resid, index=model.index)
    gfc = [q for q in resid.index if _between(q, *GFC_PEAK)]
    overlay = max(0.0, float(resid.loc[gfc].mean())) if gfc else 0.0
    worst_0810 = float(df.loc[[q for q in df.index if _between(q, "FY2008Q1", "FY2010Q4")], "pcl_bps"].max())
    return model, overlay, worst_0810, df


def run(panel, macro, banks, sample_start="FY2004Q4",
        payout=PAYOUT, start=START):
    hist = macro.loc[[q for q in macro.index if _order(q) <= _order(start)]]
    severe = next(s for s in SCENARIOS if s.name == "Severe recession")
    rows, paths, models = [], {}, {}
    for bank in banks:
        model, overlay, worst, df = fit_bank(panel, macro, bank, sample_start, start)
        sp = starting_point(panel, bank, start, payout)
        start_ratio = sp.cet1_capital / sp.rwa
        models[bank] = {"n": model.n, "r2": model.r2, "overlay_bps": overlay, "worst_2008_10_bps": worst,
                        "table": model.table(),
                        "sample": f"{df.index[0]} to {df.index[-1]}, excluding {COVID[0]}-{COVID[1]}",
                        "fitted": pd.Series(model.fitted, index=model.index), "actual": df["pcl_bps"],
                        "starting_point": sp}
        for s in SCENARIOS:
            for variant, sc in (("model", s), ("model + 2008-09 overlay",
                                               replace(s, model_overlay_bps=overlay))):
                if s.name == "Baseline" and variant != "model":
                    continue
                proj = project_capital(sc, model, macro_path(sc, hist, start), sp)
                low = min(start_ratio, float(proj["cet1_ratio"].min()))
                paths[(bank, s.name, variant)] = proj
                rows.append({"bank": bank, "scenario": s.name, "variant": variant,
                             "start_cet1_pct": 100 * start_ratio,
                             "trough_cet1_pct": 100 * low, "drawdown_bps": 10_000 * (start_ratio - low),
                             "headroom_over_11_pct_bps": 10_000 * (low - OSFI_EXPECTATION),
                             "peak_pcl_bps": float(proj["pcl_ratio_bps"].max()),
                             "cumulative_pcl_bn": float(proj["pcl"].sum() / 1000)})
        rev = reverse_stress(OSFI_EXPECTATION, sp, severe.ppnr_haircut, severe.rwa_growth_per_quarter)
        models[bank]["reverse_stress_bps"] = rev
        models[bank]["reverse_multiple_of_2008_10_worst"] = rev / worst if worst > 0 else np.nan
    res = pd.DataFrame(rows)
    return {"results": res, "paths": paths, "models": models, "ranking": ranking(res, models)}


def ranking(res, models):
    """Rank by headroom over 11% at the trough of the severe scenario (with overlay), ties broken by the reverse stress test."""
    sev = res[(res["scenario"] == "Severe recession") & (res["variant"] == "model + 2008-09 overlay")].set_index("bank")
    hc = res[(res["scenario"] == "Housing crash") & (res["variant"] == "model + 2008-09 overlay")].set_index("bank")
    t = pd.DataFrame({
        "start_cet1_pct": sev["start_cet1_pct"],
        "severe_trough_cet1_pct": sev["trough_cet1_pct"],
        "severe_headroom_bps": sev["headroom_over_11_pct_bps"],
        "housing_crash_trough_cet1_pct": hc["trough_cet1_pct"],
        "reverse_stress_bps": pd.Series({b: m["reverse_stress_bps"] for b, m in models.items()}),
        "worst_2008_10_quarter_bps": pd.Series({b: m["worst_2008_10_bps"] for b, m in models.items()}),
        "reverse_multiple_of_own_2008_10_worst": pd.Series({b: m["reverse_multiple_of_2008_10_worst"] for b, m in models.items()}),
    })
    t = t.sort_values(["severe_headroom_bps", "reverse_stress_bps"], ascending=False)
    t.insert(0, "rank", range(1, len(t) + 1))
    return t
