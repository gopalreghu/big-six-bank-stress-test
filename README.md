# Big Six Bank Stress Test

Recession stress test of Canada's six big banks. Every bank gets the same scenarios and the same loss model setup,
and all the data comes from OSFI's regulatory returns. Then I compare how close each one gets to the 11% CET1 line.

## Severe recession

Unemployment to 11%, house prices -30%, nine quarters from July 31 2026, with a model-risk overlay based on each
bank's 2008-09 losses.

| rank | bank | starting CET1 | lowest CET1 | headroom over 11% | breakeven loss rate* |
|---|---|---|---|---|---|
| 1 | TD | 14.26% | 13.48% | 248 bps | 200 bps (1.7x) |
| 2 | National Bank | 13.51% | 13.14% | 214 bps | 166 bps (1.3x) |
| 3 | CIBC | 13.40% | 12.94% | 194 bps | 169 bps (1.2x) |
| 4 | RBC | 13.49% | 12.85% | 185 bps | 205 bps (1.5x) |
| 5 | Scotiabank | 13.09% | 12.74% | 174 bps | 169 bps (2.0x) |
| 6 | BMO | 13.03% | 12.06% | 106 bps | 158 bps (1.3x) |

\* annualized PCL that takes the bank to 11% if it lasts nine quarters, with the severe scenario's earnings and RWA.
The multiple in brackets is vs the bank's worst quarter in 2008-10.

None of them go below 11% in any scenario. BMO has the least headroom. It starts with the lowest CET1 and its losses
are among the most sensitive to unemployment and house prices. The order is the same using 1998-2026 history and with
a 40% payout. At a 60% payout Scotiabank and RBC switch places.

![leaderboard](reports/leaderboard.png)
![paths](reports/cet1_paths_severe.png)

## Housing

The loss models barely react to house prices because there's no national price crash in the 2004-2026 sample, and
the housing crash scenario hardly moves capital. So there's a separate what-if: uninsured residential-secured loans,
and the CET1 hit if 5% of them default with a 30% loss. It isn't part of the ranking.

| bank | uninsured residential-secured, % of loans | CET1 hit |
|---|---|---|
| CIBC | 43% | -86 bps |
| TD | 42% (lots of HELOC-type lending) | -80 bps |
| RBC | 42% | -69 bps |
| Scotiabank | 40% | -72 bps |
| National Bank | 32% | -60 bps |
| BMO | 32% | -54 bps |

![housing](reports/housing_exposure.png)

Everything else is in [reports/RESULTS.md](reports/RESULTS.md).

## Method

- `bigsix/osfi.py` - OSFI P3 income statement (YTD converted to quarterly), M4 monthly balance sheet (loans,
  insured/uninsured mortgages, HELOC-type lending) and the BA Basel III return (CET1, RWA). The raw files are 1.1 GB.
  The six banks' rows are kept in a 0.2 MB extract in the repo.
- Validation against RBC: the OSFI-based loss ratio matches RBC's published ratio over 88 quarters (correlation 0.973,
  average gap 3 bps), and the fiscal Q4 2026 CET1 ratio (13.26%) and RWA ($792.2B) match RBC's Pillar 3 report exactly.
- `bigsix/model.py` - per bank, loss ratio on 4-quarter change in unemployment, 4-quarter house price growth and an
  IFRS 9 dummy. OLS with Newey-West SEs, FY2004-FY2026 minus the COVID quarters (81 quarters each). The unemployment
  coefficient is positive and significant for all six.
- `bigsix/scenarios.py` - baseline, severe recession, stagflation, housing crash (prices -40%, unemployment 8.5%).
- Projection is CET1 + after-tax earnings - losses - dividends over nine quarters, flat balance sheet, no buybacks,
  RWA inflation under stress. Then a reverse stress test for the breakeven loss rate.

## Running

```powershell
cd big-six-bank-stress-test
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q      # 10 tests, incl. the RBC cross-checks on real data
python run.py            # ~5s, writes reports/
```

Refresh data (1.1 GB download): `python scripts/download_data.py` then `python run.py --osfi-raw data/raw/osfi`

## Assumptions

- credit losses only, no trading, securities, pension or operational losses
- dividends at 50% of last year's earnings for all six (top of their 40-50% targets), no buybacks, flat loan book
- starting point is fiscal Q3 2026, the latest quarter OSFI has for all six (RBC and CIBC have also filed Q4)
- 11% = 4.5% minimum + 2.5% conservation buffer + 1.0% D-SIB surcharge + 3.0% Domestic Stability Buffer (cut from 3.5%
  in June 2026)

Data: OSFI (Open Government Licence - Canada), Statistics Canada, Bank of Canada, BIS via FRED.
