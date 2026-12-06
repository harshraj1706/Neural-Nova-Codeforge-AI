# Implementation log
Inspected main, backend/providers.py and README.md. Read the attached Word participant guide and all slides of the submitted idea deck. The Track 2 objective and shared submission requirements apply. The submitted factory concept provides procedural imagery, independent answers, automated validation and a dashboard.

## First backup
Inspected Python modules, frontend sources, project documents, package locks, container configuration and the configured Git remote. Added handoff, technical specification, architecture, development and API guides. The checkpoint test command was .venv/bin/python -m pytest -q (35 passed). npm run build reached Vite and failed to resolve /src/main.tsx. See docs/evidence/checkpoint-tests.txt. The initial local environment used pytest 8.4.2; requirements.txt captures the intended deployment pins.

## Sample benchmark
Ran python -m scripts.sample --db /tmp/junction-campaign-v1 --output samples --live --limit 18. Kept provider errors and matched-task identities. Generated reports and saved 54 attempt records across offline and live runs.

## Antigravity continuation
Created branch `antigravity/continuation` from `main` (`0095f91`), keeping `.env` ignored and preserving `backend/providers.py` and existing backend modules.

- Completed the frontend workbench:
  - Added `frontend/src/analysis.tsx` implementing the four remaining dashboard views (`Analytics`, `Comparison`, `Reports`, `Settings`) wired to `/api/runs/{id}`, `/api/runs/{id}/report.{csv,json,md}`, `/api/models`, and `/api/state`.
  - Added `frontend/src/main.tsx` as the nine-page application entrypoint with active-run polling and user action banners.
  - Added `frontend/src/styles.css` for the dark research workbench layout and responsive grids.
  - Extended `Model` in `frontend/src/data.ts` with optional `rate_limits`.
- Added automated tests:
  - Added `tests/test_api.py` covering sample database restoration (`samples/`), static UI serving, deterministic dataset creation, `validate_task` revalidation, full pixel- and task-level reproducibility of all 30 packaged scenes and 257 tasks, offline run execution, report exports (`csv`, `json`, `md`), error handling (`404`/`422`), and interrupted-run recovery on restart.
  - Added `frontend/tests/data.test.ts` testing client filtering, summary statistics, and matched-cohort checks.
- Verified builds, tests, config, and live provider discovery:
  - `npm --prefix frontend ci`, `npm --prefix frontend test` (2 passed), and `npm --prefix frontend run build` (`tsc --noEmit && vite build`).
  - `pytest` (39 passed).
  - `docker compose config --quiet` passed; live container build/run blocked because the Docker daemon (`dockerDesktopLinuxEngine`) was not running.
  - Live `adapters.discover()` using `.env` verified `gemini/gemini-3.1-flash-lite` and `groq/qwen/qwen3.8-27b` (`token_limit=8000` TPM), explaining the HTTP 429 burst failures in `run-277757231eec`.
  - Started `uvicorn` locally on port 3000 (`--env-file .env`); Chrome DevTools E2E could not connect because `DevToolsActivePort` was absent.

## Docker Compose runtime verification
- Verified Docker Desktop (`desktop-linux` context, Engine `29.10.1`, Compose `v5.8.1`).
- Built `junctionsight:local` and started `junctionsight-junctionsight-1` via `docker compose -p junctionsight up --build -d` on `127.0.0.1:3000`.
- Confirmed `healthy` status via `/openapi.json` healthcheck and verified built frontend assets (`GET /`, JS/CSS bundles) served by FastAPI.
- Executed E2E workflow against the container: sample restoration (`30 scenes, 257 tasks`), dataset creation (`junction-v1-2026-3`), task validation (`24 tasks` across all 9 categories), offline evaluation (`run-54eda6fa4b16`), CSV/JSON/MD exports, live 3-task Groq check (`run-6a958bd857e7`: 1 miss, 2 HTTP 429), and SQLite persistence across `docker compose -p junctionsight restart` (`33 scenes, 2 datasets, 281 tasks, 4 runs, 66 rows` in `junctionsight_junction-data`).
- Chrome DevTools remained unavailable (`DevToolsActivePort` missing), so live browser DOM interaction still awaits manual browser check or enabled remote debugging.
