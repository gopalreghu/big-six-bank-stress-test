"""Big Six stress test.

    python run.py                                   # uses data/processed/osfi_big6_extract.csv.gz (committed)
    python run.py --osfi-raw path/to/osfi/folder    # rebuild the extract from the full OSFI CSVs first
"""

import argparse
from pathlib import Path

import pandas as pd

from bigsix.battle import run
from bigsix.macro import macro_panel
from bigsix.osfi import BANKS, exposures, extract, quarterly_panel
from bigsix.report import write

ROOT = Path(__file__).resolve().parent
EXTRACT = ROOT / "data" / "processed" / "osfi_big6_extract.csv.gz"
RBC_REPORTED = ROOT / "data" / "raw" / "rbc_reported_pcl_ratio.csv"   # from RBC's supplementary financial information packages


def housing_whatif(exp, battle, default_rate=0.05, lgd=0.30):
    rows = []
    for _, e in exp.iterrows():
        sp = battle["models"][e["bank"]]["starting_point"]
        exposure = e["uninsured_housing_pct"] / 100 * sp.avg_loans
        loss = exposure * default_rate * lgd
        hit_bps = 10_000 * loss * (1 - sp.tax_rate) / sp.rwa
        rows.append({"bank": e["bank"], "uninsured_home_secured_$bn": exposure / 1000,
                     "loss_$bn": loss / 1000,
                     "cet1_hit_bps": hit_bps,
                     "cet1_after_hit_pct": 100 * sp.cet1_capital / sp.rwa - hit_bps / 100})
    return pd.DataFrame(rows).sort_values("cet1_hit_bps", ascending=False)


def validation(panel, battle):
    out = {}
    rbc = panel[panel["bank"] == "RBC"].set_index("fq")
    if RBC_REPORTED.exists():
        ref = pd.read_csv(RBC_REPORTED).set_index("fiscal_quarter")["pcl_ratio"] * 10_000
        both = pd.concat([rbc["pcl_ratio"] * 10_000, ref], axis=1, keys=["osfi", "rbc"]).dropna()
        out["RBC PCL ratio, quarters compared"] = len(both)
        out["RBC PCL ratio, correlation OSFI vs RBC-reported"] = round(float(both.corr().iloc[0, 1]), 3)
        out["RBC PCL ratio, mean absolute gap (bps)"] = round(float((both["osfi"] - both["rbc"]).abs().mean()), 1)
    q4 = rbc.loc["FY2026Q4"] if "FY2026Q4" in rbc.index else None
    if q4 is not None and pd.notna(q4.get("cet1_ratio_pct")):
        out["RBC CET1 ratio FY2026Q4, OSFI BA return (%)"] = round(float(q4["cet1_ratio_pct"]), 2)
        out["RBC CET1 ratio FY2026Q4, RBC Pillar 3 (%)"] = 13.26
        out["RBC RWA FY2026Q4, OSFI ($bn)"] = round(float(q4["rwa"]) / 1000, 1)
        out["RBC RWA FY2026Q4, RBC Pillar 3 ($bn)"] = 792.2
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--osfi-raw", default=None,
                    help="folder with banks_quarterly_p3.csv, banks_monthly_m4.csv "
                                                     "(or m4_big6.csv) and banks_quarterly_ba.csv")
    ap.add_argument("--out", default=str(ROOT / "reports"))
    a = ap.parse_args()
    if a.osfi_raw:
        raw = Path(a.osfi_raw)
        m4 = raw / "m4_big6.csv" if (raw / "m4_big6.csv").exists() else raw / "banks_monthly_m4.csv"
        ext = extract(raw / "banks_quarterly_p3.csv", m4, raw / "banks_quarterly_ba.csv")
        EXTRACT.parent.mkdir(parents=True, exist_ok=True)
        ext.to_csv(EXTRACT, index=False)
        print(f"wrote {EXTRACT} ({len(ext):,} rows)")
    panel = quarterly_panel(pd.read_csv(EXTRACT))
    macro = macro_panel(ROOT / "data" / "raw" / "macro")
    banks = list(BANKS.values())
    battle = run(panel, macro, banks)
    rob = []
    for label, kw in [("main: 2004-2026 history, 50% payout", {}),
                      ("longer history: 1998-2026", {"sample_start": "FY1998Q1"}),
                      ("dividends at 40% of earnings", {"payout": 0.40}),
                      ("dividends at 60% of earnings", {"payout": 0.60})]:
        r = battle if not kw else run(panel, macro, banks, **kw)
        rk = r["ranking"]
        rob.append({"variant": label, "order (best to worst)": " > ".join(rk.index),
                    "lowest trough": f"{rk['severe_trough_cet1_pct'].min():.2f}% ({rk['severe_trough_cet1_pct'].idxmin()})"})
    exp = exposures(panel)
    write(Path(a.out), battle, exp, housing_whatif(exp, battle), pd.DataFrame(rob),
          validation(panel, battle), banks)
    print(battle["ranking"].round(2).to_string())
    print(f"\nreport: {Path(a.out) / 'RESULTS.md'}")


if __name__ == "__main__":
    main()
