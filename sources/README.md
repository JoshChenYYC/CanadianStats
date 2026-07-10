# Source Inventory

This directory contains benchmark datasets for the Canadian finance calculator.

Year folders are grouped by the latest data year represented by the dataset, not by the year the file was downloaded. For example, `2024/` contains a Statistics Canada income table whose current benchmark year is 2024.

## Runtime Path

The backend finds this directory through `BENCHMARK_SOURCES_DIR`.

- Docker: `docker-compose.yml` mounts `./sources` to `/sources` and sets `BENCHMARK_SOURCES_DIR=/sources`.
- No Docker: when running `uvicorn` from `backend/`, set `BENCHMARK_SOURCES_DIR=../sources`.

## Local-Only Large Datasets

The following raw CSV files exceed GitHub's 100 MB per-file limit and are intentionally excluded by the repository's `.gitignore`. Their smaller `*_MetaData.csv` companions remain tracked.

On the original development machine, the files are stored at:

| Dataset | Repository path | Full local path | Official table |
| --- | --- | --- | --- |
| Income by age and province | `sources/2024/statcan-income-by-age-province-11100239/11100239.csv` | `C:\Projects\CanadianStats\sources\2024\statcan-income-by-age-province-11100239\11100239.csv` | [Statistics Canada `11-10-0239-01`](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1110023901) |
| Assets, debts, and net worth by age | `sources/2023/statcan-assets-debts-net-worth-by-age-11100016/11100016.csv` | `C:\Projects\CanadianStats\sources\2023\statcan-assets-debts-net-worth-by-age-11100016\11100016.csv` | [Statistics Canada `11-10-0016-01`](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1110001601) |

For a fresh clone or a different machine, download the full CSV for the listed Statistics Canada table and place it at the corresponding repository path. An AI working in another local repository can use the full paths above to read these shared files directly, provided this project remains at `C:\Projects\CanadianStats`.

## Current Scoring Sources

These files are loaded by the active scoring API:

- `2024/statcan-income-by-age-province-11100239/11100239.csv`
  - Statistics Canada table `11-10-0239-01`
  - 2024 employment-income benchmark by age group and province
  - Active slice: `Total - Gender`, `Employment income`, `Median income (excluding zeros)`
- `2025/cmhc-percentile-rents-urban-centres-2025.xlsx`
  - CMHC 2025 percentile rent workbook
  - Active slice: `Pooled CA` sheet, province rows, 1-bedroom `50th Percentile (Median)` rents
- `2023/statcan-asset-resilience-by-province-11100083/11100083.csv`
  - Statistics Canada table `11-10-0083-01`
  - 2023 savings or financial cushion context by province
  - Active slice: persons 18 to 64, LIM-AT income measure, resilient for at least three months, estimate

The source metadata returned by `GET /api/score/sources` should match this list.

## Full Folder Layout

- `2025/`
  - `cmhc-rental-market-report-data-canada-2025.xlsx`
  - `cmhc-percentile-rents-urban-centres-2025.xlsx`
- `2024/`
  - `statcan-income-by-age-province-11100239/`
    - `11100239.csv`
    - `11100239_MetaData.csv`
- `2023/`
  - `statcan-asset-resilience-by-province-11100083/`
    - `11100083.csv`
    - `11100083_MetaData.csv`
  - `statcan-assets-debts-net-worth-by-age-11100016/`
    - `11100016.csv`
    - `11100016_MetaData.csv`
- `2020/`
  - `statcan-student-debt-at-graduation-37100255/`
    - `37100255.csv`
    - `37100255_MetaData.csv`

## Context Or Later-Phase Sources

- `2025/cmhc-rental-market-report-data-canada-2025.xlsx`
  - CMHC 2025 rental market report workbook
  - Supplemental vacancy, turnover, condo-rental, arrears, and average-rent context
  - Not the current scoring API rent source
- `2023/statcan-assets-debts-net-worth-by-age-11100016/`
  - Statistics Canada table `11-10-0016-01`
  - Wealth and balance-sheet context
  - Use carefully because comparisons are household or family oriented
- `2020/statcan-student-debt-at-graduation-37100255/`
  - Statistics Canada table `37-10-0255-01`
  - Intended for a later student-debt module

## Core Calculator Inputs

- `age`
- `province`
- `annual_income`
- `monthly_rent`
- `savings`
- `total_debt`

## Benchmark Mapping

- `age` maps to a Statistics Canada age band.
- `province` maps to Statistics Canada and CMHC geography.
- `annual_income` maps to the income benchmark.
- `monthly_rent` maps to the CMHC rent benchmark.
- `savings` maps to asset resilience context.
- `total_debt` contributes to the liquid position calculation.

## Audit Notes

See `../docs/source-audit.md` for the source-year summary, active benchmark slices, observed row counts, and calculator caveats.

Top caveats for the current calculator:

- The active rent benchmark uses CMHC pooled small-centre province rows, not city-specific CMA or zone rows.
- The active calculator covers the ten provinces; territories appear in some source files but are not part of the current scoring slice.
- Income is individual employment income, while asset-resilience and balance-sheet sources use broader person, household, or economic-family concepts.
- Source years are mixed: 2024 income, 2025 rent, and 2023 asset resilience.

## Updating Sources

When adding a newer dataset, create or use the folder for the benchmark year represented by that data. Keep source filenames stable where possible, and update the scoring source metadata if the active file path changes.
