# Benchmark source inventory

Production uses `backend/data/benchmarks.v1.json`, a small deterministic artifact committed to Git. Raw files in this directory are maintainer inputs for regeneration and audits; they are not required to run the application.

## Active sources

| Role | Official source | Local input |
| --- | --- | --- |
| Income percentiles | Statistics Canada 2021 Census Income Explorer, 2020 employment income | `2021/statcan-income-explorer-98-505-X2021002/*.json` |
| Income chart | Statistics Canada table 11-10-0239-01, 2024 | `2024/statcan-income-by-age-province-11100239/11100239.csv` |
| Rent | CMHC 2025 percentile rents for urban centres | `2025/cmhc-percentile-rents-urban-centres-2025.xlsx` |
| Asset-resilience context | Statistics Canada table 11-10-0083-01, 2023 | `2023/statcan-asset-resilience-by-province-11100083/11100083.csv` |

The official URLs and SHA-256 hashes used for the current artifact are embedded in the artifact and exposed by `GET /api/score/sources`.

The full 11-10-0239-01 CSV is approximately 376 MB and exceeds GitHub's per-file limit, so it remains ignored. Download the full CSV from the [official Statistics Canada table](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1110023901) and place it at the path above before regenerating.

## Deterministic regeneration

From `backend/` with all raw inputs present:

```powershell
.\.venv\Scripts\python.exe scripts\generate_benchmarks.py
.\.venv\Scripts\python.exe scripts\generate_benchmarks.py --check
```

The generator filters the exact active rows, calculates provenance hashes, sorts JSON keys, and emits no timestamp. Identical source files therefore produce byte-identical output. Review and commit changes to the artifact only when intentionally updating a source or transformation.

For a second implementation of the raw-source checks, run:

```powershell
.\.venv\Scripts\python.exe scripts\verify_score_sources.py
```

## Supplemental sources

The rental-market report, assets/debts/net-worth table, and student-debt table are research material only. They do not affect the current score because their population concepts do not align cleanly with the calculator inputs. See `docs/source-audit.md` for the detailed audit.
