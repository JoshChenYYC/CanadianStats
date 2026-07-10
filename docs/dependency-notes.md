# Dependency Security Notes

Last reviewed: 2026-06-09. This note reflects the current dependency state after local compatibility updates.

## Evidence Reviewed

- `frontend/package.json` and `frontend/package-lock.json`
- `backend/requirements.txt`
- `npm ls --depth=0 --json`
- `npm outdated --json`
- `npm audit --json`
- `npm audit --omit=dev --json`
- `python -m pip install -r backend\requirements.txt`
- `python backend\scripts\verify_score_sources.py`
- `python backend\scripts\smoke_score_extremes.py`
- `python -m pip index versions <package>` for backend top-level packages

`pip-audit` and `uv` were not installed in this environment, so the backend section is a version review and install/smoke verification, not a Python vulnerability audit. The active `python` is 3.14.4; backend requirements now install successfully in the local `.venv`.

## Frontend

Current package specs and lockfile resolutions:

| Package | Spec | Locked/current | Latest seen |
| --- | --- | --- | --- |
| `next` | `^14.2.35` | `14.2.35` | `16.2.9` |
| `eslint-config-next` | `^14.2.35` | `14.2.35` | `16.2.9` |
| `react` | `^18.2.0` | `18.3.1` | `19.2.7` |
| `react-dom` | `^18.2.0` | `18.3.1` | `19.2.7` |
| `@supabase/auth-helpers-nextjs` | `^0.8.0` | `0.8.7` | `0.15.0` |
| `@supabase/supabase-js` | `^2.39.3` | `2.108.1` | Current within range |
| `postcss` | `^8.4.33` | `8.5.15` | Current within range |
| `tailwindcss` | `^3.4.1` | `3.4.19` | `4.3.0` |
| `typescript` | `^5.3.3` | `5.9.3` | `6.0.3` |

What is currently patched or as-current-as-allowed:

- `npm outdated` reports `current == wanted` for the packages it lists, so the lockfile is already at the newest versions allowed by the existing semver ranges.
- The direct project `postcss` package is locked at `8.5.15`, above the vulnerable `<8.5.10` range reported by npm audit.
- `next` and `eslint-config-next` are locked at `14.2.35`, which is the newest release allowed by the current `^14.2.35` specs.

What remains:

- Default `npm audit --json` reports 5 vulnerable package entries: 4 high and 1 moderate.
- Production-only `npm audit --omit=dev --json` reports 2 vulnerable package entries: `next` high and Next's nested `postcss` moderate.
- `next@14.2.35` remains in multiple advisory ranges covering DoS, request smuggling, image/cache behavior, WebSocket-upgrade SSRF, i18n middleware/proxy bypass, and XSS/cache-poisoning issues. npm reports the available fix as `next@16.2.9`, a semver-major upgrade.
- `next` still bundles `postcss@8.4.31` under `node_modules/next/node_modules/postcss`, so the direct `postcss@8.5.15` patch does not remove the nested advisory.
- The dev/lint chain has a remaining `glob` advisory through `@next/eslint-plugin-next` and `eslint-config-next`. npm reports the available fix as `eslint-config-next@16.2.9`, also semver-major.

Breaking or non-trivial frontend upgrades:

- Clearing the npm audit findings requires moving `next` and `eslint-config-next` from 14.x to 16.x. npm's audit fix target was `16.2.9`.
- `next@16.2.9` requires Node `>=20.9.0` and accepts React `^18.2.0` or `^19.0.0`, but the framework major jump should be treated as a breaking application upgrade.
- `eslint-config-next@16.2.9` requires `eslint >=9.0.0`; the project currently locks `eslint@8.57.1`, so lint tooling must be upgraded alongside it.
- `@supabase/auth-helpers-nextjs@0.15.0` is marked deprecated by npm. Moving away from it likely requires an application-code migration, commonly to the supported Supabase SSR/client helpers.
- Tailwind 4, TypeScript 6, React 19, and ESLint 10 are newer major lines. They are not required by the npm audit result, but they should be planned separately if the project modernizes the frontend stack.

## Backend

Current requirement constraints and dry-run resolution:

| Package | Requirement | Dry-run resolved | Latest seen |
| --- | --- | --- | --- |
| `fastapi` | `==0.115.*` | `0.115.14` | `0.136.3` |
| `uvicorn` | `==0.34.*` | `0.34.3` | `0.49.0` |
| `supabase` | `==2.9.0` | `2.9.0` | `2.31.0` |
| `openai` | `==1.68.2` | `1.68.2` | `2.41.0` |
| `anthropic` | `==0.18.*` | `0.18.1` | `0.109.0` |
| `pydantic` | `>=2.12,<3` | `2.13.4` | `2.13.4` |
| `pydantic-settings` | `>=2.12,<3` | `2.14.1` | `2.14.1` |
| `python-multipart` | `==0.0.9` | `0.0.9` | `0.0.32` |
| `email-validator` | `==2.1.*` | `2.1.2` | `2.3.0` |
| `qdrant-client` | `==1.18.*` | `1.18.0` | `1.18.0` |
| `httpx` | `==0.26.*` | `0.26.0` | `0.28.1` |

What is currently patched or as-current-as-allowed:

- `pydantic` and `pydantic-settings` were moved to current 2.x ranges so the backend installs on Python 3.14 without compiling old `pydantic-core`.
- `qdrant-client` was moved to `1.18.*`, which installs on Python 3.14.
- The direct `numpy` dependency was removed; the only previous usage was a placeholder random embedding and now uses Python's standard library.
- `fastapi`, `uvicorn`, `anthropic`, `pydantic`, `pydantic-settings`, `email-validator`, and `qdrant-client` resolve to the latest releases allowed by their current pins/ranges.
- `qdrant-client==1.18.*` is already on the latest top-level version seen by `pip index`.
- Backend requirements installed successfully in `backend/.venv` with Python 3.14. Source verification and extreme score smoke scripts passed.

What remains:

- No Python vulnerability audit was completed because `pip-audit` is not installed. Run a real audit before treating the backend as cleared.
- Several backend packages are intentionally held to older minor or major lines: `fastapi 0.115.x`, `uvicorn 0.34.x`, `httpx 0.26.x`, and exact pins for `supabase`, `openai`, and `python-multipart`.
- Docker uses `python:3.10-slim`; local Windows verification used Python 3.14. Keep both paths in mind when changing backend dependencies.

Breaking or non-trivial backend upgrades:

- `openai` latest is 2.x, so moving from `1.68.2` to the latest line is a major SDK upgrade.
- `anthropic` is still pre-1.0; moving from `0.18.1` to `0.109.0` can include breaking SDK changes despite not crossing `1.0`.
- `httpx` is pre-1.0; moving from `0.26.0` to `0.28.1` should be tested for client/API behavior changes.
- `supabase` remains on major 2, but `2.9.0` to `2.31.0` is a large SDK gap and should be validated against auth, database, storage, and realtime usage.
- FastAPI, Pydantic, and Uvicorn upgrades are not semver-major in the usual sense, but the project should still run endpoint, model-validation, and middleware tests because these packages are central to request parsing and response validation.
