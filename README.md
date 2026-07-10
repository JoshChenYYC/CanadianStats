# How Cooked Am I - Canadian Finance Calculator

A local Canadian finance scorecard app with a Next.js frontend and a FastAPI backend. The calculator compares user inputs against local benchmark data in `sources/` and returns a score, source-backed highlights, and a roast-style summary.

## What Runs

- Frontend: Next.js app at `http://localhost:3000`
- Backend: FastAPI app at `http://localhost:8000`
- API docs: `http://localhost:8000/docs`
- Score endpoint: `POST http://localhost:8000/api/score/calculate`
- Source metadata endpoint: `GET http://localhost:8000/api/score/sources`

The score calculator uses local benchmark files. Supabase, OpenAI, Anthropic, and Qdrant settings are only needed when you use auth, LLM, or vector database features.

## Run With Docker

Prerequisite: Docker Desktop.

From PowerShell in `C:\Projects\CanadianStats`:

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
docker compose up --build
```

Open `http://localhost:3000`.

Docker Compose mounts `.\sources` into the backend container as `/sources` and sets `BENCHMARK_SOURCES_DIR=/sources`, so the benchmark CSV and workbook files are available without extra setup.

If your machine only has the older Compose command, use:

```powershell
docker-compose up --build
```

Stop the stack with:

```powershell
docker compose down
```

If you have GNU Make installed, `make dev` is a shortcut for the Docker development stack.

## Run Without Docker

Prerequisites:

- Node.js 18+
- Python 3.10+; the current local setup has also been verified on Python 3.14

Start the backend in one PowerShell terminal:

```powershell
cd C:\Projects\CanadianStats
if (!(Test-Path backend\.env)) { Copy-Item .env.example backend\.env }
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

`backend\.env` should keep `BENCHMARK_SOURCES_DIR=../sources` when you run `uvicorn` from the `backend/` directory.

Start the frontend in a second PowerShell terminal:

```powershell
cd C:\Projects\CanadianStats
if (!(Test-Path frontend\.env.local)) {
@'
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_SUPABASE_URL=
NEXT_PUBLIC_SUPABASE_ANON_KEY=
NEXT_PUBLIC_SHOW_SCORE_PRESETS=true
NEXT_PUBLIC_SHOW_SOURCE_DETAILS=true
'@ | Set-Content frontend\.env.local
}
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`.

## Smoke Tests

With the backend running, verify health and source loading:

```powershell
Invoke-RestMethod http://localhost:8000/
Invoke-RestMethod http://localhost:8000/api/score/sources
```

Try a score calculation:

```powershell
Invoke-RestMethod `
  -Method Post `
  -Uri http://localhost:8000/api/score/calculate `
  -ContentType 'application/json' `
  -Body '{"age":30,"province":"Ontario","annual_income":75000,"monthly_rent":1800,"savings":12000,"total_debt":5000}'
```

## Environment Variables

Use `.env.example` as the template.

Core local variables:

- `BENCHMARK_SOURCES_DIR`: path to the `sources/` folder. Use `/sources` in Docker and `../sources` when running the backend from `backend/`.
- `CORS_ORIGINS`: comma-separated frontend origins allowed by FastAPI.
- `NEXT_PUBLIC_API_URL`: browser-facing backend URL, usually `http://localhost:8000`.

Calculator feature flags:

- `NEXT_PUBLIC_SHOW_SCORE_PRESETS`: set to `false` to hide the preset examples in the calculator UI. Any other value, including blank, shows them.
- `NEXT_PUBLIC_SHOW_SOURCE_DETAILS`: set to `false` to hide source details in the calculator UI. Any other value, including blank, shows them.

Optional integration variables:

- `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_KEY`: needed for auth and Supabase-backed endpoints.
- `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`: frontend Supabase client settings.
- `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`: needed only for LLM endpoints.
- `QDRANT_URL`, `QDRANT_API_KEY`, `QDRANT_COLLECTION_NAME`: needed only for vector database endpoints.

Restart the frontend after changing any `NEXT_PUBLIC_*` value.

## Data Sources

Benchmark data lives under `sources/`. Year folders are grouped by the latest data year represented by the dataset, not by download date.

Current scoring API sources:

- Income benchmark: `sources/2024/statcan-income-by-age-province-11100239/11100239.csv`
- Rent benchmark: `sources/2025/cmhc-percentile-rents-urban-centres-2025.xlsx`
- Savings or cushion benchmark: `sources/2023/statcan-asset-resilience-by-province-11100083/11100083.csv`

See `sources/README.md` for the full inventory and guidance on adding or replacing source data.

## Useful Commands

```powershell
# Docker development stack
docker compose up --build

# Backend only, without Docker
cd C:\Projects\CanadianStats\backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Frontend only, without Docker
cd C:\Projects\CanadianStats\frontend
npm run dev
```

## Project Layout

```text
backend/      FastAPI application and API routes
frontend/     Next.js application
sources/      Local benchmark datasets grouped by benchmark year
supabase/     Supabase migrations and seed files
.env.example  Local environment template
docker-compose.yml
```
