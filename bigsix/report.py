"""Charts and the Markdown report."""

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from .battle import OSFI_EXPECTATION  # noqa: E402

# fixed colour per bank
BANK_COLORS = {"RBC": "#257de0", "TD": "#f47230", "BMO": "#00b894", "BNS": "#f2a600", "CIBC": "#ee7fac",
               "National Bank": "#6a4ce2"}
TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"


def _axes(ax, title, ylabel):
    ax.set_title(title, loc="left", fontsize=12, color=TEXT, pad=12)
    ax.set_ylabel(ylabel, color=MUTED)
    ax.tick_params(colors=MUTED, labelsize=9)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def chart_paths(paths, banks, start_ratios, scenario, path):
    fig, ax = plt.subplots(figsize=(8, 4.6), dpi=150)
    ends = []
    for b in banks:
        proj = paths[(b, scenario, "model + 2008-09 overlay")]
        y = [100 * start_ratios[b]] + list(100 * proj["cet1_ratio"])
        x = list(range(len(y)))
        ax.plot(x, y, color=BANK_COLORS[b], linewidth=2, label=b)
        ends.append((y[-1], b))
    # labels at the right edge, nudged so they don't overlap
    ends.sort()
    last = -1e9
    for val, b in ends:
        pos = max(val, last + 0.13)
        ax.text(len(y) - 1 + 0.15, pos, b, color=TEXT, fontsize=8, va="center")
        last = pos
    ax.axhline(100 * OSFI_EXPECTATION, color="#ec4647", linewidth=1.2, linestyle="--")
    ax.text(0.1, 100 * OSFI_EXPECTATION + 0.06, "OSFI expectation 11.0%", fontsize=8, color=TEXT)
    ax.set_xticks(range(len(y)), ["start"] + [f"Q{i}" for i in range(1, len(y))])
    ax.set_xlim(-0.2, len(y) + 1.2)
    _axes(ax, f"CET1 ratio, nine quarters of a {scenario.lower()} (with 2008-09 overlay)", "CET1 ratio (%)")
    ax.legend(frameon=False, fontsize=8, ncol=6, loc="upper center", bbox_to_anchor=(0.5, -0.1))
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def chart_headroom(rank, path):
    fig, ax = plt.subplots(figsize=(8, 3.8), dpi=150)
    banks = list(rank.index)
    vals = list(rank["severe_headroom_bps"])
    ax.barh(range(len(banks)), vals, height=0.6, color=[BANK_COLORS[b] for b in banks])
    for i, v in enumerate(vals):
        ax.text(v + 3, i, f"{v:.0f} bps", va="center", fontsize=8, color=TEXT)
    ax.set_yticks(range(len(banks)), [f"#{r}  {b}" for r, b in zip(rank["rank"], banks)])
    ax.invert_yaxis()
    ax.set_xlim(0, max(vals) * 1.2)
    ax.set_title("CET1 headroom above 11% at the worst point of a severe recession",
                 loc="left",
                 fontsize=11, color=TEXT, pad=12)
    ax.set_xlabel("basis points above OSFI's 11.0% expectation (100 bps = 1 percentage point)",
                  color=MUTED, fontsize=9)
    ax.tick_params(colors=MUTED, labelsize=9)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def chart_housing(exp, path):
    e = exp.set_index("bank").sort_values("uninsured_housing_pct", ascending=False)
    fig, ax = plt.subplots(figsize=(8, 3.8), dpi=150)
    ax.barh(range(len(e)), e["uninsured_mortgages_pct"], height=0.6, color="#257de0",
            label="uninsured residential mortgages")
    ax.barh(range(len(e)), e["heloc_type_pct"], left=e["uninsured_mortgages_pct"], height=0.6,
            color="#f47230",
            label="other lending secured by homes (HELOC-type)", edgecolor="white", linewidth=1)
    for i, v in enumerate(e["uninsured_housing_pct"]):
        ax.text(v + 0.6, i, f"{v:.0f}%", va="center", fontsize=8, color=TEXT)
    ax.set_yticks(range(len(e)), e.index)
    ax.invert_yaxis()
    ax.set_xlim(0, e["uninsured_housing_pct"].max() * 1.18)
    ax.set_title("Housing exposure without government insurance, % of each bank's loans",
                 loc="left", fontsize=11,
                 color=TEXT, pad=12)
    ax.tick_params(colors=MUTED, labelsize=9)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=2)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def _md(df, digits=2, index=True):
    d = df.reset_index() if index else df
    cols = [str(c) for c in d.columns]
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in d.astype(object).itertuples(index=False):
        out.append("| " + " | ".join(f"{v:,.{digits}f}" if isinstance(v, float) else str(v) for v in r) + " |")
    return "\n".join(out)


def write(out, battle, exp, housing_whatif, robustness,
          validation, banks):
    out.mkdir(parents=True, exist_ok=True)
    rank = battle["ranking"]
    res = battle["results"]
    models = battle["models"]
    start = {b: models[b]["starting_point"].cet1_capital / models[b]["starting_point"].rwa for b in banks}
    chart_paths(battle["paths"], banks, start, "Severe recession", out / "cet1_paths_severe.png")
    chart_headroom(rank, out / "leaderboard.png")
    chart_housing(exp, out / "housing_exposure.png")
    res.to_csv(out / "scenario_results.csv", index=False)
    rank.to_csv(out / "ranking.csv")
    exp.to_csv(out / "housing_exposure.csv", index=False)
    housing_whatif.to_csv(out / "housing_loss_whatif.csv", index=False)
    robustness.to_csv(out / "ranking_robustness.csv", index=False)
    mt = pd.DataFrame({b: {"sample": m["sample"], "n": m["n"], "R2": round(m["r2"], 2),
                           "unemployment coef (bps per pt)": round(m["table"].loc["d_unemployment_4q", "coef"], 1),
                           "unemployment p": round(m["table"].loc["d_unemployment_4q", "p_value"], 3),
                           "house price coef (bps per %)": round(m["table"].loc["hpi_growth_4q", "coef"], 2),
                           "house price p": round(m["table"].loc["hpi_growth_4q", "p_value"], 3),
                           "2008-09 overlay (bps)": round(m["overlay_bps"], 1)} for b, m in models.items()}).T
    mt.index.name = "bank"
    sp = pd.DataFrame({b: {"CET1 ratio %": 100 * start[b],
                           "CET1 capital $bn": m["starting_point"].cet1_capital / 1000,
                           "RWA $bn": m["starting_point"].rwa / 1000,
                           "avg loans $bn": m["starting_point"].avg_loans / 1000,
                           "pre-provision pre-tax earnings $bn/qtr": m["starting_point"].ppnr_quarterly / 1000,
                           "tax rate %": 100 * m["starting_point"].tax_rate,
                           "dividends assumed $bn/qtr": m["starting_point"].common_dividends / 1000}
                       for b, m in models.items()}).T
    sp.index.name = "bank"
    scen = res[res["variant"] == "model + 2008-09 overlay"].pivot(index="bank", columns="scenario",
                                                                  values="trough_cet1_pct")
    summary = {"ranking": rank.round(3).reset_index().to_dict(orient="records"), "validation": validation,
               "start_quarter": models[banks[0]]["starting_point"].quarter}
    (out / "summary.json").write_text(json.dumps(summary, indent=2, default=str))
    winner, last = rank.index[0], rank.index[-1]
    (out / "RESULTS.md").write_text(f"""# Big Six Bank Stress Test: results

All six banks are run through the same OSFI data, loss model and scenarios. Start: fiscal {summary['start_quarter']} (July 31, 2026), the latest quarter with capital,
earnings and balance-sheet data for all six. Threshold: OSFI's 11.0% CET1 expectation for big banks.

## Leaderboard (severe recession: unemployment to 11%, house prices -30%, with the 2008-09 overlay)

{_md(rank)}

{winner} has the most room above 11% and {last} the least. All six stay above 11% in every
scenario. "Reverse stress" is the annualized loss rate that would have to hold for nine straight quarters
to pull CET1 down to 11%. The last column compares it with each bank's worst quarter in 2008-10.

![leaderboard](leaderboard.png)

![paths](cet1_paths_severe.png)

## Lowest CET1 ratio (%) in each scenario (with the 2008-09 overlay)

{_md(scen)}

## Ranking under other assumptions

{_md(robustness, index=False)}

## Housing exposure

Share of each bank's loans secured by homes with no government mortgage insurance (OSFI M4, {exp['as_of'].iloc[0]}):

{_md(exp.set_index('bank')[['loans_bn', 'residential_mortgages_pct', 'uninsured_mortgages_pct', 'heloc_type_pct', 'uninsured_housing_pct']])}

![housing](housing_exposure.png)

The historical models barely react to house prices because there's no nationwide house-price crash in the
data, so the "Housing crash" scenario moves little. This table is a separate what-if where 5% of uninsured
home-secured loans default and lose 30%, taken after tax and all at once:

{_md(housing_whatif.set_index('bank'))}

## Each bank's loss model

{_md(mt, digits=3)}

## Starting points (OSFI returns, $ billions)

{_md(sp)}

## Checks against RBC's own reports

{_md(pd.DataFrame({"check": list(validation), "value": [str(v) for v in validation.values()]}), index=False)}

## Limits

- Credit losses only. Trading, securities, pension and operational losses are not modelled.
- Dividends are assumed at 50% of last year's earnings for every bank (the robustness table also tries 40% and 60%).
  Share buybacks are assumed suspended. Balance sheets are held flat.
- OSFI's income statement data are consolidated regulatory returns, which can differ slightly from the banks'
  published numbers (see the RBC checks above).
- The models are fitted on 2004-2026 history, which has no housing crash in it, so the housing what-if is shown separately.
""")
