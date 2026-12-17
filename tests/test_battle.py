"""Runs on the committed OSFI extract (real data)."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bigsix.battle import last_four, run, starting_point
from bigsix.macro import macro_panel
from bigsix.model import ols_hac
from bigsix.osfi import BANKS, exposures, quarterly_panel
from bigsix.scenarios import SCENARIOS, StartingPoint, constant_pcl_cet1_min, reverse_stress

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def panel():
    return quarterly_panel(pd.read_csv(ROOT / "data" / "processed" / "osfi_big6_extract.csv.gz"))


@pytest.fixture(scope="module")
def battle(panel):
    return run(panel, macro_panel(ROOT / "data" / "raw" / "macro"), list(BANKS.values()))


def test_last_four():
    assert last_four("FY2026Q3") == ["FY2025Q4", "FY2026Q1", "FY2026Q2", "FY2026Q3"]


def test_rbc_matches_its_own_reports(panel):
    rbc = panel[panel["bank"] == "RBC"].set_index("fq")
    ref = pd.read_csv(ROOT / "data" / "raw" / "rbc_reported_pcl_ratio.csv").set_index("fiscal_quarter")["pcl_ratio"]
    both = pd.concat([rbc["pcl_ratio"], ref], axis=1, keys=["osfi", "rbc"]).dropna()
    assert len(both) >= 80
    assert both.corr().iloc[0, 1] > 0.95
    assert (both["osfi"] - both["rbc"]).abs().mean() * 10_000 < 5           # within 5 bps on average
    assert rbc.loc["FY2026Q4", "cet1_ratio_pct"] == pytest.approx(13.26)    # RBC Pillar 3 KM1
    assert rbc.loc["FY2026Q4", "rwa"] == pytest.approx(792_193, rel=1e-4)


def test_every_bank_has_a_complete_starting_point(panel):
    for b in BANKS.values():
        sp = starting_point(panel, b)
        assert 0.12 < sp.cet1_capital / sp.rwa < 0.16
        assert 0.15 < sp.tax_rate < 0.30 and sp.ppnr_quarterly > 0 and sp.avg_loans > 100_000


def test_battle_ranking_and_scenarios(battle):
    rk = battle["ranking"]
    assert list(rk["rank"]) == [1, 2, 3, 4, 5, 6]
    assert (rk["severe_trough_cet1_pct"] > 11).all()
    assert (rk["severe_trough_cet1_pct"] <= rk["start_cet1_pct"]).all()
    res = battle["results"]
    assert set(res["scenario"]) == {s.name for s in SCENARIOS}
    # the overlay can only make things worse
    a = res[res["variant"] == "model"].set_index(["bank", "scenario"])["trough_cet1_pct"]
    b = res[res["variant"] == "model + 2008-09 overlay"].set_index(["bank", "scenario"])["trough_cet1_pct"]
    assert (b <= a.loc[b.index] + 1e-9).all()
    for b_, m in battle["models"].items():
        assert m["table"].loc["d_unemployment_4q",
                              "coef"] > 0               # higher unemployment -> more losses


def test_exposures_add_up(panel):
    e = exposures(panel)
    assert len(e) == 6
    assert np.allclose(e["uninsured_housing_pct"], e["uninsured_mortgages_pct"] + e["heloc_type_pct"])
    assert (e["residential_mortgages_pct"] >= e["uninsured_mortgages_pct"]).all()


def test_reverse_stress_solves_the_threshold():
    sp = StartingPoint("FY2026Q3", cet1_capital=13_000, rwa=100_000, avg_loans=150_000, ppnr_quarterly=800,
                       tax_rate=0.25, common_dividends=300, preferred_dividends=0)
    bps = reverse_stress(0.11, sp, 0.15, 0.015)
    assert constant_pcl_cet1_min(bps, sp, 0.15, 0.015) == pytest.approx(0.11, abs=1e-6)


def test_ols_hac_recovers_coefficients():
    rng = np.random.default_rng(0)
    x = pd.DataFrame({"a": rng.normal(size=400)})
    y = pd.Series(2 + 3 * x["a"] + rng.normal(scale=0.5, size=400))
    r = ols_hac(y, x)
    assert r.coef[1] == pytest.approx(3, abs=0.15) and r.r2 > 0.9
