"""OSFI returns -> quarterly panel for the Big Six.

  P3  income statement (YTD, $000s)    -> PCL, pre-tax income, taxes, net income
  M4  balance sheet (month end, $000s) -> loans, residential mortgages, HELOC-type lending
  BA  Basel III capital (quarter end)  -> CET1 ratio, RWA

extract() keeps only the six banks and the items used, quarterly_panel() turns it into
one row per bank and fiscal quarter in $ millions.
"""

import csv
import re

import numpy as np
import pandas as pd

BANKS = {"27997": "RBC", "27999": "TD", "27998": "BMO", "28000": "BNS", "27996": "CIBC",
         "28002": "National Bank"}
NAMES = {"RBC": "Royal Bank of Canada", "TD": "Toronto-Dominion Bank", "BMO": "Bank of Montreal",
         "BNS": "Bank of Nova Scotia (Scotiabank)", "CIBC": "Canadian Imperial Bank of Commerce",
         "National Bank": "National Bank of Canada"}

P3 = {"8463": "pcl", "1285": "pretax", "1286": "tax_current", "1287": "tax_deferred", "1109": "net_income"}
LOANS = {"0524": "loans_gov_canada", "0526": "loans_foreign_gov", "0534": "loans_individuals",
         "0572": "loans_business", "2057": "loans_fi", "2067": "leases", "0540": "mortgages_res_insured",
         "0542": "mortgages_res_uninsured", "0608": "mortgages_reverse", "2117": "mortgages_nonres"}
M4 = {**LOANS, "1076": "personal_secured_by_residential", "1045": "total_assets"}
BA = {"1000": "cet1_ratio_pct", "1202": "rwa"}


def _rows(path, keep_addr, period_cols):
    with open(path, encoding="utf-8-sig", newline="") as f:
        r = csv.reader(f)
        header = next(r)
        idx = {name: i for i, name in enumerate(header)}
        i_id = idx["Id"]
        i_addr = next(i for n, i in idx.items() if n.startswith("Data Point Address/"))
        i_val = next(i for n, i in idx.items() if n.startswith("Measure Value"))
        i_per = [next(i for n, i in idx.items() if n.startswith(c)) for c in period_cols]
        for row in r:
            if row[i_id] in BANKS and row[i_addr] in keep_addr:
                yield [BANKS[row[i_id]], keep_addr[row[i_addr]], *[row[i] for i in i_per], row[i_val]]


def extract(p3_csv, m4_csv, ba_csv):
    """Long table: bank, item, period, value ($ thousands, or % for the CET1 ratio)."""
    out = []
    for bank, item, fq, val in _rows(p3_csv, P3, ("Fiscal Quarter",)):
        out.append(("P3", bank, item, fq, val))
    for bank, item, month, val in _rows(m4_csv, M4, ("Calendar Month",)):
        out.append(("M4", bank, item, month, val))
    for bank, item, fq, val in _rows(ba_csv, BA, ("Fiscal Quarter",)):
        out.append(("BA", bank, item, fq, val))
    df = pd.DataFrame(out, columns=["return", "bank", "item", "period", "value"])
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    return df.dropna(subset=["value"]).drop_duplicates(["return", "bank", "item", "period"])


def _fq_label(s):
    """'Q3 - 2026' -> 'FY2026Q3'."""
    m = re.match(r"Q(\d) - (\d{4})", s)
    return f"FY{m.group(2)}Q{m.group(1)}"


def fiscal_quarter_of_month(ts):
    fy = ts.year + 1 if ts.month >= 11 else ts.year
    q = 1 if ts.month in (11, 12, 1) else 2 if ts.month in (2, 3, 4) else 3 if ts.month in (5, 6, 7) else 4
    return f"FY{fy}Q{q}"


def _order(fq):
    return int(fq[2:6]), int(fq[-1])


def quarterly_panel(ext):
    """One row per (bank, fiscal quarter) in $ millions. P3 is year-to-date, so each quarter
    is this quarter's YTD minus last quarter's (Q1 is its own YTD).
    """
    p3 = ext[ext["return"] == "P3"].copy()
    p3["fq"] = p3["period"].map(_fq_label)
    p3 = p3.pivot_table(index=["bank", "fq"], columns="item", values="value", aggfunc="first") / 1000.0
    p3 = p3.reindex(columns=list(P3.values())).reset_index()
    p3["fy"] = p3["fq"].str[2:6].astype(int)
    p3["q"] = p3["fq"].str[-1].astype(int)
    p3 = p3.sort_values(["bank", "fy", "q"])
    for c in P3.values():
        prev = p3.groupby(["bank", "fy"])[c].shift(1)
        p3[c] = np.where(p3["q"] == 1, p3[c], p3[c] - prev)
    # a quarter is usable only if the previous quarter of the same fiscal year is there too
    complete = p3.groupby(["bank", "fy"])["q"].transform(lambda s: s.diff().fillna(s.iloc[0]).eq(1).cummin())
    p3 = p3[complete.astype(bool)]
    p3["tax"] = p3["tax_current"].fillna(0) + p3["tax_deferred"].fillna(0)
    p3["ppnr"] = p3["pretax"] + p3["pcl"]

    m4 = ext[ext["return"] == "M4"].copy()
    m4["month"] = pd.to_datetime(m4["period"])
    m4 = m4.pivot_table(index=["bank", "month"], columns="item", values="value", aggfunc="first")
    m4 = m4.reindex(columns=list(M4.values())).fillna(0.0) / 1000.0
    m4["loans"] = m4[[c for c in LOANS.values() if c in m4.columns]].sum(axis=1)
    m4["residential_mortgages"] = m4[["mortgages_res_insured", "mortgages_res_uninsured",
                                      "mortgages_reverse"]].sum(axis=1)
    m4 = m4.reset_index()
    m4["fq"] = m4["month"].map(fiscal_quarter_of_month)
    bal = m4.groupby(["bank", "fq"]).agg(avg_loans=("loans", "mean"), months=("loans", "size"),
                                         residential_mortgages=("residential_mortgages", "last"),
                                         uninsured_mortgages=("mortgages_res_uninsured", "last"),
                                         heloc_type=("personal_secured_by_residential", "last"),
                                         loans_end=("loans", "last"),
                                         last_month=("month", "max")).reset_index()

    ba = ext[ext["return"] == "BA"].copy()
    ba["fq"] = ba["period"].map(_fq_label)
    ba = ba.pivot_table(index=["bank", "fq"], columns="item", values="value", aggfunc="first")
    ba = ba.reindex(columns=list(BA.values())).reset_index()
    ba["rwa"] = ba["rwa"] / 1000.0
    ba["cet1_capital"] = ba["cet1_ratio_pct"] / 100.0 * ba["rwa"]

    panel = bal.merge(p3.drop(columns=["fy", "q"]), on=["bank", "fq"],
                      how="outer").merge(ba, on=["bank", "fq"], how="left")
    panel["pcl_ratio"] = 4 * panel["pcl"] / panel["avg_loans"]          # annualized, like the banks report it
    panel = panel.sort_values(["bank", "fq"], key=lambda s: s.map(_order) if s.name == "fq" else s)
    return panel.reset_index(drop=True)


def exposures(panel):
    """Housing exposure at the latest month-end, as shares of loans."""
    last = panel.dropna(subset=["loans_end"]).sort_values("last_month").groupby("bank").tail(1)
    out = pd.DataFrame({
        "bank": last["bank"], "as_of": last["last_month"].dt.strftime("%Y-%m-%d"),
        "loans_bn": last["loans_end"] / 1000,
        "residential_mortgages_pct": 100 * last["residential_mortgages"] / last["loans_end"],
        "uninsured_mortgages_pct": 100 * last["uninsured_mortgages"] / last["loans_end"],
        "heloc_type_pct": 100 * last["heloc_type"] / last["loans_end"],
    })
    out["housing_secured_pct"] = out["residential_mortgages_pct"] + out["heloc_type_pct"]
    out["uninsured_housing_pct"] = out["uninsured_mortgages_pct"] + out["heloc_type_pct"]
    return out.reset_index(drop=True)
