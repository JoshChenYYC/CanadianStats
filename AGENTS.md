# CanadianStats repository instructions

CanadianStats is a focused Next.js and FastAPI application for Canadian affordability benchmarks and an explainable personal-finance score.

## Architecture

- `frontend/`: Next.js, React, TypeScript, and Tailwind CSS.
- `backend/app/`: FastAPI endpoints, Pydantic contracts, and score service.
- `backend/data/benchmarks.v1.json`: committed production benchmark artifact.
- `backend/scripts/generate_benchmarks.py`: deterministic raw-source transformation.
- `sources/`: official raw and supplemental data used only for regeneration and audits.

## Standards

- Use TypeScript for frontend code and type hints for Python.
- Keep the score explainable and update `docs/methodology.md` whenever formulas, weights, source slices, or assumptions change.
- Do not call the composite financial score a percentile. Only the income metric is a Census-derived percentile estimate.
- Do not load large raw sources at runtime. Production must use the committed artifact.
- Validate external data, reject non-finite values, and keep all model scores bounded from 0 to 100.
- Preserve source provenance and deterministic artifact generation.
- Keep the API limited to the finance product; do not add unrelated template integrations.

## Verification

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\validate_benchmark_artifact.py
.\.venv\Scripts\python.exe -m unittest discover -s app\tests -v

cd ..\frontend
npm run build
```

When the ignored raw StatsCan income CSV is available, also run `generate_benchmarks.py --check`.
