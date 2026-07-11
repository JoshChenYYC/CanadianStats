# Scoring Methodology

CanadianStats is an educational benchmarking tool, not financial advice or a validated measure of financial health. It produces one heuristic `financial_score` from 0 to 100 and three explainable components. Only the Income component is a Census-derived percentile estimate.

## Inputs and comparison group

The calculator accepts age (20–40), province, optional CMHC metro area, gross annual employment income, monthly rent, accessible savings and investments, and total debt. It covers Canada's ten provinces. Territories, taxes, household size, dependants, childcare, transportation, home ownership, debt type, interest rates, and locked-in assets are outside the model.

Income is individual employment income. Rent is a median one-bedroom market benchmark. Asset resilience is a province-level contextual statistic for people aged 18–64; it is displayed in the dashboard and result notes but does not enter the personal score.

## Income percentile

The income component uses 2021 Census Income Explorer cutpoints for 2020 employment income by province and five-year age band. Available points are the 10th, 25th, 50th, 75th, 90th, and 95th through 99th percentiles.

For an income `x` between adjacent cutpoints `(x0, p0)` and `(x1, p1)`, the estimate is piecewise linear:

```text
income_percentile = p0 + ((x - x0) / (x1 - x0)) * (p1 - p0)
```

The model adds `(0, 0)` as the lower anchor, returns 1 for zero income, and caps the reported estimate at 99 above the highest cutpoint. Linear interpolation assumes incomes are distributed uniformly inside each interval. That is convenient and explainable, but it is an approximation rather than a reconstructed income distribution.

## Rent pressure

```text
rent_burden = monthly_rent / max(annual_income / 12, 1)
market_rent_ratio = monthly_rent / selected_CMHC_median_rent
rent_score = 0.80 * burden_score + 0.20 * market_rent_score
```

The burden score is linearly interpolated through `(0%,100)`, `(20%,88)`, `(30%,72)`, `(40%,48)`, `(50%,24)`, and `(70%,0)`. Values above 70% receive 0.

The market comparison receives 100 at or below 0.8 times the benchmark, then interpolates through `(1.0,82)`, `(1.2,64)`, `(1.5,42)`, and `(2.0,12)` before reaching 0 above twice the benchmark. A selected metro benchmark takes precedence; otherwise the province benchmark is used. Zero rent receives a neutral rent score of 60 because market-rent comparisons are not meaningful in that case.

## Financial cushion

```text
rent_runway_months = savings / monthly_rent
runway_score = clamp(rent_runway_months * 17, 0, 100)

debt_to_income = total_debt / max(annual_income, 1)
debt_score = clamp(100 - debt_to_income * 55, 0, 100)

net_liquid_position = savings - total_debt
net_liquid_months = net_liquid_position / monthly_rent
net_liquid_score = clamp(50 + net_liquid_months * 12, 0, 100)

cushion_score = 0.35 * runway_score
              + 0.30 * debt_score
              + 0.35 * net_liquid_score
```

For zero rent, runway and net-liquid months use bounded special cases from -6 to 6 months to avoid division by zero. All component scores are clamped to 0–100.

## Composite score and tiers

```text
financial_score = 0.45 * income_percentile
                + 0.35 * rent_score
                + 0.20 * cushion_score
```

The weights and thresholds are product heuristics chosen to emphasize earning position and housing pressure while retaining a smaller liquidity/debt signal. They have not been fitted to outcomes or validated as a population percentile.

| Score | Tier |
| ---: | --- |
| 85–100 | Top Shelf |
| 70–84.9 | Thriving |
| 55–69.9 | Holding On |
| 40–54.9 | Medium Rare |
| 25–39.9 | Crispy |
| 0–24.9 | Deep Fried |

## Worked example

For a 30-year-old Ontario renter with $75,000 annual income, $1,800 monthly rent, $12,000 savings, and $5,000 debt, the current artifact produces:

- Income percentile: 74.5
- Rent score: 67.5; rent is 28.8% of gross income and 1.50 times the province benchmark
- Cushion score: 97.7; savings equal 6.7 months of rent and net liquid position is $7,000
- Financial score: `0.45(74.5) + 0.35(67.5) + 0.20(97.7) = 76.7`, tier “Thriving”

## Sources and limitations

The model intentionally combines the strongest available sources even though their reference years differ: 2020 Census income distributions, 2024 income-chart medians, 2025 CMHC rents, and 2023 asset-resilience context. Different publication cycles and population concepts prevent these from being a single statistically unified survey.

The versioned runtime artifact records official URLs and SHA-256 hashes for the raw inputs. See `sources/README.md` for regeneration and audit instructions and `docs/source-audit.md` for the detailed source review.
