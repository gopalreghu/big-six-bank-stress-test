# Big Six Bank Stress Test: results

All six banks are run through the same OSFI data, loss model and scenarios. Start: fiscal FY2026Q3 (July 31, 2026), the latest quarter with capital,
earnings and balance-sheet data for all six. Threshold: OSFI's 11.0% CET1 expectation for big banks.

## Leaderboard (severe recession: unemployment to 11%, house prices -30%, with the 2008-09 overlay)

| index | rank | start_cet1_pct | severe_trough_cet1_pct | severe_headroom_bps | housing_crash_trough_cet1_pct | reverse_stress_bps | worst_2008_10_quarter_bps | reverse_multiple_of_own_2008_10_worst |
|---|---|---|---|---|---|---|---|---|
| TD | 1 | 14.26 | 13.48 | 248.12 | 14.18 | 199.65 | 119.32 | 1.67 |
| National Bank | 2 | 13.51 | 13.14 | 213.92 | 13.51 | 165.79 | 131.94 | 1.26 |
| CIBC | 3 | 13.40 | 12.94 | 194.41 | 13.40 | 168.87 | 140.29 | 1.20 |
| RBC | 4 | 13.49 | 12.85 | 185.05 | 13.47 | 204.53 | 139.14 | 1.47 |
| BNS | 5 | 13.09 | 12.74 | 173.88 | 13.09 | 169.15 | 85.67 | 1.97 |
| BMO | 6 | 13.03 | 12.06 | 106.24 | 12.69 | 157.71 | 117.86 | 1.34 |

TD has the most room above 11% and BMO the least. All six stay above 11% in every
scenario. "Reverse stress" is the annualized loss rate that would have to hold for nine straight quarters
to pull CET1 down to 11%. The last column compares it with each bank's worst quarter in 2008-10.

![leaderboard](leaderboard.png)

![paths](cet1_paths_severe.png)

## Lowest CET1 ratio (%) in each scenario (with the 2008-09 overlay)

| bank | Housing crash | Severe recession | Stagflation |
|---|---|---|---|
| BMO | 12.69 | 12.06 | 12.78 |
| BNS | 13.09 | 12.74 | 13.09 |
| CIBC | 13.40 | 12.94 | 13.40 |
| National Bank | 13.51 | 13.14 | 13.51 |
| RBC | 13.47 | 12.85 | 13.49 |
| TD | 14.18 | 13.48 | 14.15 |

## Ranking under other assumptions

| variant | order (best to worst) | lowest trough |
|---|---|---|
| main: 2004-2026 history, 50% payout | TD > National Bank > CIBC > RBC > BNS > BMO | 12.06% (BMO) |
| longer history: 1998-2026 | TD > National Bank > CIBC > RBC > BNS > BMO | 12.03% (BMO) |
| dividends at 40% of earnings | TD > National Bank > CIBC > RBC > BNS > BMO | 12.35% (BMO) |
| dividends at 60% of earnings | TD > National Bank > CIBC > BNS > RBC > BMO | 11.78% (BMO) |

## Housing exposure

Share of each bank's loans secured by homes with no government mortgage insurance (OSFI M4, 2026-09-30):

| bank | loans_bn | residential_mortgages_pct | uninsured_mortgages_pct | heloc_type_pct | uninsured_housing_pct |
|---|---|---|---|---|---|
| CIBC | 615.44 | 47.02 | 39.86 | 3.26 | 43.12 |
| National Bank | 328.86 | 38.05 | 21.70 | 10.75 | 32.45 |
| BNS | 780.96 | 46.63 | 37.29 | 3.13 | 40.42 |
| BMO | 700.47 | 28.41 | 22.76 | 8.91 | 31.67 |
| RBC | 1,124.63 | 45.96 | 37.97 | 3.96 | 41.93 |
| TD | 1,038.81 | 32.73 | 23.48 | 18.86 | 42.34 |

![housing](housing_exposure.png)

The historical models barely react to house prices because there's no nationwide house-price crash in the
data, so the "Housing crash" scenario moves little. This table is a separate what-if where 5% of uninsured
home-secured loans default and lose 30%, taken after tax and all at once:

| bank | uninsured_home_secured_$bn | loss_$bn | cet1_hit_bps | cet1_after_hit_pct |
|---|---|---|---|---|
| CIBC | 262.89 | 3.94 | 85.96 | 12.54 |
| TD | 431.41 | 6.47 | 79.59 | 13.46 |
| BNS | 313.74 | 4.71 | 72.09 | 12.37 |
| RBC | 460.02 | 6.90 | 69.38 | 12.80 |
| National Bank | 104.44 | 1.57 | 60.41 | 12.91 |
| BMO | 219.15 | 3.29 | 53.65 | 12.49 |

## Each bank's loss model

| bank | sample | n | R2 | unemployment coef (bps per pt) | unemployment p | house price coef (bps per %) | house price p | 2008-09 overlay (bps) |
|---|---|---|---|---|---|---|---|---|
| RBC | FY2004Q4 to FY2026Q3, excluding FY2020Q2-FY2021Q4 | 81 | 0.550 | 15.900 | 0.006 | -0.780 | 0.080 | 36.500 |
| TD | FY2004Q4 to FY2026Q3, excluding FY2020Q2-FY2021Q4 | 81 | 0.470 | 15.900 | 0.001 | -0.250 | 0.502 | 19.500 |
| BMO | FY2004Q4 to FY2026Q3, excluding FY2020Q2-FY2021Q4 | 81 | 0.450 | 14.200 | 0.001 | -1.070 | 0.053 | 27.100 |
| BNS | FY2004Q4 to FY2026Q3, excluding FY2020Q2-FY2021Q4 | 81 | 0.540 | 13.400 | 0.000 | 0.080 | 0.840 | 1.700 |
| CIBC | FY2004Q4 to FY2026Q3, excluding FY2020Q2-FY2021Q4 | 81 | 0.570 | 11.000 | 0.040 | -0.680 | 0.080 | 18.300 |
| National Bank | FY2004Q4 to FY2026Q3, excluding FY2020Q2-FY2021Q4 | 81 | 0.190 | 9.300 | 0.001 | -0.070 | 0.873 | 19.600 |

## Starting points (OSFI returns, $ billions)

| bank | CET1 ratio % | CET1 capital $bn | RWA $bn | avg loans $bn | pre-provision pre-tax earnings $bn/qtr | tax rate % | dividends assumed $bn/qtr |
|---|---|---|---|---|---|---|---|
| RBC | 13.49 | 104.95 | 777.99 | 1,097.10 | 8.27 | 21.78 | 2.84 |
| TD | 14.26 | 93.17 | 653.37 | 1,018.92 | 6.02 | 19.64 | 2.02 |
| BMO | 13.03 | 59.25 | 454.76 | 691.95 | 3.83 | 25.78 | 1.15 |
| BNS | 13.09 | 64.52 | 492.87 | 776.19 | 4.49 | 24.50 | 1.26 |
| CIBC | 13.40 | 49.48 | 369.26 | 609.72 | 3.74 | 19.50 | 1.27 |
| National Bank | 13.51 | 26.85 | 198.75 | 321.82 | 1.83 | 23.36 | 0.61 |

## Checks against RBC's own reports

| check | value |
|---|---|
| RBC PCL ratio, quarters compared | 88 |
| RBC PCL ratio, correlation OSFI vs RBC-reported | 0.973 |
| RBC PCL ratio, mean absolute gap (bps) | 3.0 |
| RBC CET1 ratio FY2026Q4, OSFI BA return (%) | 13.26 |
| RBC CET1 ratio FY2026Q4, RBC Pillar 3 (%) | 13.26 |
| RBC RWA FY2026Q4, OSFI ($bn) | 792.2 |
| RBC RWA FY2026Q4, RBC Pillar 3 ($bn) | 792.2 |

## Limits

- Credit losses only. Trading, securities, pension and operational losses are not modelled.
- Dividends are assumed at 50% of last year's earnings for every bank (the robustness table also tries 40% and 60%).
  Share buybacks are assumed suspended. Balance sheets are held flat.
- OSFI's income statement data are consolidated regulatory returns, which can differ slightly from the banks'
  published numbers (see the RBC checks above).
- The models are fitted on 2004-2026 history, which has no housing crash in it, so the housing what-if is shown separately.
