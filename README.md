# CanadianStats

CanadianStats is a full-stack Canadian affordability dashboard and personal-finance benchmark calculator. It compares income, rent, savings, and debt with Statistics Canada and CMHC data, then returns an explainable 0–100 financial score. Only the income component is a Census-derived percentile; the composite is deliberately presented as a heuristic score.

## Product capabilities

- Compare all ten provinces by employment-income median, one-bedroom rent, rent share of income, and asset resilience.
- Filter dashboard rankings by age band, province, and available CMHC metro rent area.
- Calculate income percentile, rent pressure, savings runway, debt exposure, and net liquid position for ages 20–40.
- Inspect source years, provenance, benchmark caveats, and the assumptions behind every score.
- Run from a fresh clone using a 32 KB committed benchmark artifact; the 376 MB raw StatsCan table is required only when regenerating or auditing that artifact.

Read [the complete methodology](docs/methodology.md) before interpreting the score.

## Architecture

- Frontend: Next.js 14, React, TypeScript, and Tailwind CSS
- Backend: Python, FastAPI, and Pydantic
- Data: deterministic JSON artifact generated from StatsCan JSON/CSV and CMHC XLSX sources
- Deployment: Vercel frontend and Dockerized Render API

The active API surface is:

- `POST /api/score/calculate`
- `GET /api/score/benchmarks`
- `GET /api/score/rent-locations`
- `GET /api/score/sources`
- `GET /health`

## Local development

With Docker Desktop:

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Open `http://localhost:3000`; FastAPI documentation is at `http://localhost:8000/docs`.

Without Docker, use Node.js 18+ and Python 3.10+:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

In another terminal:

```powershell
cd frontend
npm ci
npm run dev
```

## Tests and data verification

```powershell
cd backend
.\.venv\Scripts\python.exe -m unittest discover -s app\tests -v
.\.venv\Scripts\python.exe scripts\validate_benchmark_artifact.py

cd ..\frontend
npm run build
```

When all raw source files are locally available, verify deterministic regeneration:

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\generate_benchmarks.py --check
```

See [the source inventory](sources/README.md) for official downloads, hashes, and regeneration behavior.

## Deployment

The repository includes a Render Blueprint for the backend. Create the Render Blueprint first and confirm `https://<service>.onrender.com/health` succeeds. In Vercel, import the same repository with `frontend` as the Root Directory and set:

```text
NEXT_PUBLIC_API_URL=https://<service>.onrender.com
BACKEND_API_URL=https://<service>.onrender.com
```

After Vercel assigns the production URL, set Render's `CORS_ORIGINS` to that exact origin and redeploy the API. Render is configured to deploy only after CI passes; Vercel can use its normal Git-based deployments.

## Honest résumé description

Built a Canadian affordability analytics platform with Next.js, TypeScript, FastAPI, and Docker; reconciled multi-year Statistics Canada and CMHC datasets into a reproducible benchmark artifact; and developed an explainable scoring model covering Census-derived income percentiles, rent pressure, liquidity runway, and debt exposure. Add “deployed” only after the public Vercel and Render URLs are live.

## Limitations

This is an educational comparison tool, not financial advice. It does not model taxes, household composition, home ownership, childcare, transportation, debt type, interest rates, or local housing differences beyond available CMHC rent areas. Source years and population concepts differ; these limitations are documented rather than hidden.
