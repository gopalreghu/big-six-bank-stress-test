"""Macro series on the banks' fiscal calendar (Oct 31 year end, so Q1 = Nov-Jan ... Q4 = Aug-Oct).

Monthly series are averaged over each fiscal quarter. The quarterly BIS house price index goes into
the fiscal quarter it overlaps by two months (calendar Q1 -> fiscal Q2, calendar Q4 -> next year's Q1).
"""

import csv
import json

import pandas as pd


def fiscal_quarter(year, month):
    if month in (11, 12):
        return f"FY{year + 1}Q1"
    q = {1: 1, 2: 2, 3: 2, 4: 2, 5: 3, 6: 3, 7: 3, 8: 4, 9: 4, 10: 4}[month]
    return f"FY{year}Q{q}"


def calendar_to_fiscal(year, cal_q):
    """Calendar quarter -> the fiscal quarter that shares two of its months."""
    return f"FY{year + 1}Q1" if cal_q == 4 else f"FY{year}Q{cal_q + 1}"


def _monthly_to_fiscal(s, name):
    df = s.dropna().to_frame(name)
    df["fq"] = [fiscal_quarter(d.year, d.month) for d in df.index]
    g = df.groupby("fq")[name]
    out = g.mean()[g.count() == 3]          # only complete quarters
    return out


def load_unemployment(statcan_json):
    """StatCan v2062815: unemployment rate, Canada, 15+, seasonally adjusted (monthly, %)."""
    data = json.loads(statcan_json.read_text(encoding="utf-8"))
    obj = next(x["object"] for x in data if x["object"]["vectorId"] == 2062815)
    s = pd.Series({pd.Timestamp(p["refPer"]): float(p["value"]) for p in obj["vectorDataPoint"]}).sort_index()
    return _monthly_to_fiscal(s, "unemployment")


def load_overnight_rate(boc_csv):
    """Bank of Canada V122514: overnight rate, monthly average (%)."""
    with open(boc_csv, encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    start = rows.index(["OBSERVATIONS"]) + 1
    header = rows[start]
    col = header.index("V122514")
    vals = {pd.Timestamp(r[0]): float(r[col]) for r in rows[start + 1:] if len(r) > col and r[col]}
    return _monthly_to_fiscal(pd.Series(vals).sort_index(), "overnight_rate")


def load_house_prices(bis_csv):
    """BIS residential property prices, Canada, nominal, 2010 = 100 (quarterly, via FRED QCAN628BIS)."""
    df = pd.read_csv(bis_csv)
    df.columns = ["date", "hpi"]
    df["date"] = pd.to_datetime(df["date"])
    df["fq"] = [calendar_to_fiscal(d.year, (d.month - 1) // 3 + 1) for d in df["date"]]
    return df.set_index("fq")["hpi"]


def _order(fq):
    return int(fq[2:6]), int(fq[-1])


def macro_panel(raw):
    df = pd.concat([load_unemployment(raw / "statcan_unemployment_nhpi.json"),
                    load_overnight_rate(raw / "boc_rates.csv"),
                    load_house_prices(raw / "bis_house_prices_QCAN628BIS.csv")], axis=1)
    df = df.loc[sorted(df.index, key=_order)]
    df.index.name = "fiscal_quarter"
    df["d_unemployment_4q"] = df["unemployment"] - df["unemployment"].shift(4)
    df["hpi_growth_4q"] = 100 * (df["hpi"] / df["hpi"].shift(4) - 1)
    df["d_rate_4q"] = df["overnight_rate"] - df["overnight_rate"].shift(4)
    return df
