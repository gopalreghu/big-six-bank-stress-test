import csv

import pandas as pd
import pytest

from bigsix.osfi import extract, fiscal_quarter_of_month, quarterly_panel

P3_HDR = ["Fiscal Year/Année fiscale", "Fiscal Quarter", "Trimestre fiscal", "Id",
          "Total All Banks/Total Industry Groups/FIs",
          "x", "Industry Group", "y", "Return/Relevé", "Return Title", "z",
          "Data Point Address/Adresse de point de donnée",
          "Data Point Address Label", "w", "FI Inactive Date/Date d'inactivité IFF",
          "Measure Value/Valeur de mesure"]
M4_HDR = ["Calendar Year/Année civile", "Calendar Month/Mois civil", "Id",
          "Total All Banks/Total Industry Groups/FIs", "x",
          "Industry Group", "y", "Return/Relevé", "Return Title", "z",
          "Data Point Address/Adresse de point de donnée",
          "Data Point Address Label", "w", "FI Inactive Date/Date d'inactivité IFF",
          "Measure Value/Valeur de mesure"]


def _write(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, quoting=csv.QUOTE_ALL)
        w.writerow(header)
        w.writerows(rows)


def p3row(fq, addr, val, bank="27997"):
    return [fq[-4:], fq, "", bank, "RBC", "", "", "", "P3", "", "", addr, "", "", "9999-12-31", f"{val:.2f}"]


def m4row(month, addr, val, bank="27997"):
    return [month[:4], month, bank, "RBC", "", "", "", "M4", "", "", addr, "", "", "9999-12-31", f"{val:.2f}"]


def test_fiscal_calendar():
    assert fiscal_quarter_of_month(pd.Timestamp("2025-11-30")) == "FY2026Q1"
    assert fiscal_quarter_of_month(pd.Timestamp("2026-01-31")) == "FY2026Q1"
    assert fiscal_quarter_of_month(pd.Timestamp("2026-04-30")) == "FY2026Q2"
    assert fiscal_quarter_of_month(pd.Timestamp("2026-10-31")) == "FY2026Q4"


@pytest.fixture
def tiny(tmp_path):
    # year-to-date PCL of 100, 250, 450, 700 -> quarterly 100, 150, 200, 250
    p3 = [p3row(f"Q{q} - 2025", "8463", ytd * 1000) for q, ytd in zip(range(1, 5), [100, 250, 450, 700])]
    p3 += [p3row(f"Q{q} - 2025", "1285", ytd * 1000) for q, ytd in zip(range(1, 5), [1000, 2000, 3000, 4000])]
    p3 += [p3row("Q1 - 2025", "8463", 999_000, bank="99999")]          # another bank: must be ignored
    months = pd.date_range("2024-11-30", "2025-10-31", freq="ME").strftime("%Y-%m-%d")
    m4 = [m4row(m, "0534", 40_000_000) for m in months] + [m4row(m, "0542", 60_000_000) for m in months]
    ba = [p3row("Q4 - 2025", "1000", 13.5), p3row("Q4 - 2025", "1202", 800_000_000)]
    for r in ba:
        r[8] = "BA"
    _write(tmp_path / "p3.csv", P3_HDR, p3)
    _write(tmp_path / "m4.csv", M4_HDR, m4)
    _write(tmp_path / "ba.csv", P3_HDR, ba)
    return extract(tmp_path / "p3.csv", tmp_path / "m4.csv", tmp_path / "ba.csv")


def test_extract_keeps_only_big_six_and_wanted_items(tiny):
    assert set(tiny["bank"]) == {"RBC"}
    assert set(tiny["item"]) >= {"pcl", "pretax", "loans_individuals", "mortgages_res_uninsured",
                                 "cet1_ratio_pct", "rwa"}


def test_quarterly_panel_decumulates_and_annualizes(tiny):
    p = quarterly_panel(tiny).set_index("fq")
    assert list(p.loc[["FY2025Q1", "FY2025Q2", "FY2025Q3", "FY2025Q4"], "pcl"]) == [100, 150, 200, 250]
    assert p.loc["FY2025Q2", "avg_loans"] == pytest.approx(100_000)          # $ millions
    assert p.loc["FY2025Q2", "pcl_ratio"] == pytest.approx(4 * 150 / 100_000)
    assert p.loc["FY2025Q4", "cet1_capital"] == pytest.approx(0.135 * 800_000)
    assert p.loc["FY2025Q3", "ppnr"] == pytest.approx(1000 + 200)
