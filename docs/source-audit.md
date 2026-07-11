# Source Audit

Audited on 2026-06-19 from local files under `sources/`. The backend scoring service was read only to verify which source paths and filters are active. No source files were moved.

## Data Years And Roles

| Dataset | Local file | Data years observed | Role for calculator |
| --- | --- | --- | --- |
| Income Explorer, 2021 Census | `sources/2021/statcan-income-explorer-98-505-X2021002/` | 2020 income year, 2021 Census product | Active income percentile source. Current slice uses employment-income percentile cutpoints by province for ages `20 to 24 years`, `25 to 29 years`, `30 to 34 years`, `35 to 39 years`, and `40 to 44 years`. |
| Income by age, gender, source, and geography | `sources/2024/statcan-income-by-age-province-11100239/11100239.csv` | 1976-2024 | Active income benchmark. Current slice uses 2024, ten provinces, `Total - Gender`, `Employment income`, `Median income (excluding zeros)`, and age bands `15 to 24 years`, `25 to 34 years`, `35 to 44 years`. |
| CMHC percentile rents | `sources/2025/cmhc-percentile-rents-urban-centres-2025.xlsx` | 2025 | Active rent benchmark. Current slices use province rows from `Pooled CA` and metro rows from `Met Areas`, selecting 1-bedroom `50th Percentile (Median)` rents. A selected metro takes precedence over the province fallback. |
| Asset resilience | `sources/2023/statcan-asset-resilience-by-province-11100083/11100083.csv` | 1999, 2005, 2012, 2016, 2019, 2023 | Active savings or cushion context. Current slice uses 2023, ten provinces, persons 18 to 64, national after-tax low income measure, resilient for at least three months, estimate. |
| CMHC rental market report | `sources/2025/cmhc-rental-market-report-data-canada-2025.xlsx` | 2024-2025 comparisons, 2025 report | Supplemental context for vacancy, turnover, condo-rental, arrears, and average-rent indicators. Not the active scoring rent file. |
| Assets, debts, and net worth | `sources/2023/statcan-assets-debts-net-worth-by-age-11100016/11100016.csv` | 1999, 2005, 2012, 2016, 2019, 2023 | Later-phase debt and balance-sheet context. Use carefully because rows are economic-family oriented and age is based on the major income earner. |
| Student debt at graduation | `sources/2020/statcan-student-debt-at-graduation-37100255/37100255.csv` | 2015, 2020 | Later-phase student-debt context. Represents graduating classes and province of study, not all residents with student debt. |

## Observed Dimensions

| Source | Row count | Key dimensions | Quality or missing-value notes |
| --- | ---: | --- | --- |
| Income `11100239.csv` | 1,914,600 | 25 geographies, 8 age groups, 3 gender values, 16 income sources, 5 statistics | 444,323 blank values with `F`; many rows carry `A` through `E` quality flags. |
| Asset resilience `11100083.csv` | 11,880 | 11 geographies, 10 age or family-type groups, 2 income measures, 3 resilience horizons, estimate/lower/upper CI | 72 blank values with `F`; 1,716 rows marked `E`, use with caution. |
| Assets/debts/net worth `11100016.csv` | 1,428,840 | 21 geographies, 30 asset/debt categories, 7 age groups, 3 economic-family types, 6 statistics, estimate/lower/upper CI | 523,206 blank values; includes `F`, `x`, `..`, and many `E` rows. |
| Student debt `37100255.csv` | 124,740 | 11 geographies, 6 study levels, 15 field groups, 3 gender values, 3 debt-source types, 7 statistics | 68,057 blank values; includes `x`, `..`, and `E` rows. |
| CMHC percentile rents workbook | 3 sheets | `Met Areas`, `Pooled CA`, `Pooled CA_Built in 2000+` | Uses `a` to `d` reliability codes. `d` means poor, use with caution. `**` means suppressed or not statistically reliable. |
| CMHC rental market report workbook | 8 sheets | Table of contents plus tables 1.0, 4.1, 4.2, 5.0, 6.0, 6.1, 6.2 | Uses `a` to `d`, `**`, and statistical-significance markers such as arrows, `-`, and `++`. |

## Active Benchmark Values

These are the current scoring slices observed from the local source files.

| Province | Income 15-24 | Income 25-34 | Income 35-44 | 1BR median rent | Asset resilient, 18-64, 3 months |
| --- | ---: | ---: | ---: | ---: | ---: |
| Newfoundland and Labrador | 11,600 | 42,400 | 60,700 | 733 | 61.5% |
| Prince Edward Island | 13,400 | 47,000 | 50,400 | 1,000 | 57.6% |
| Nova Scotia | 14,100 | 45,300 | 59,700 | 896 | 64.3% |
| New Brunswick | 14,300 | 46,100 | 57,000 | 775 | 57.3% |
| Quebec | 12,300 | 50,400 | 61,500 | 700 | 70.5% |
| Ontario | 13,000 | 49,800 | 64,700 | 1,200 | 70.8% |
| Manitoba | 15,200 | 44,500 | 55,900 | 856 | 70.6% |
| Saskatchewan | 13,000 | 46,300 | 60,000 | 900 | 67.0% |
| Alberta | 14,600 | 49,000 | 62,800 | 1,188 | 73.4% |
| British Columbia | 14,600 | 50,200 | 63,600 | 1,050 | 76.1% |

## Calculator Caveats

- Geography coverage is uneven. The active scoring slice uses the ten provinces only. Income has territories and selected CMAs, asset resilience excludes territories, and CMHC rent data includes major centres, zones, and pooled smaller centres.
- Rent remains an interpretation risk. A selected CMHC metro uses its metro median; otherwise the fallback uses pooled small-centre province rows for privately initiated apartment structures of 3 or more units. Neither necessarily represents a specific building, lease, or neighbourhood.
- Income and rent are not household-adjusted. Income percentile now uses individual employment-income Census cutpoints, while the chart still uses 2024 individual employment-income medians and rent remains a unit-level market benchmark.
- Asset resilience is contextual, not a direct savings-dollar threshold. The active row is a provincial percentage of persons aged 18 to 64 who are asset resilient for at least three months under the LIM-AT measure.
- Source years are mixed. The current calculator combines 2020 Census income percentile cutpoints, 2024 income medians for the chart, 2025 rent, and 2023 asset-resilience context.
- The active age mapping is narrow. The currently used income bands support ages 20-40 in the backend, with ages 35-40 mapped to the broader `35 to 44 years` StatCan band.
- Balance-sheet and student-debt files should stay out of current scoring until their population concepts are reconciled. Balance-sheet rows are economic-family based and often refer to the major income earner; student-debt rows are by graduating class, province of study, level of study, and field of study.
- Future loaders should treat source quality flags as first-class data. StatCan sources include `F`, `E`, `x`, and `..`; CMHC workbooks use `**` and `d` quality markers.
