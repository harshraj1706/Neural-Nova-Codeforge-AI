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

## Stabilization and paired Docker evaluation
- Diagnosed Docker Gemini discovery failure: inside the container, `gemini-2.5-flash-lite` and `gemini-2.5-flash` return `HTTP 404` from `generateContent`, while `gemini-3.1-flash-lite` and `gemini-3.5-flash-lite` return `HTTP 200` on image probes (`~2.1s`). The initial failure occurred when a single transient `connection failed` on catalog fetch was cached for 15 minutes.
- Updated `backend/adapters.py`:
  - Added `TokenPacer` (60s sliding-window TPM tracker + minimum per-provider spacing, dynamically tightened from `x-ratelimit-limit-tokens` headers).
  - Added bounded exponential backoff with jitter (`_call_paced_with_retry`, max 3 retries by default) for transient `HTTP 429`, `502/503/504`, and connection errors; immediate failure on `401/403/404` or malformed responses.
  - Added `discover(force=False)` with 60s failure TTL and 1 transient catalog retry, expanding Gemini candidate probing to `candidates[:4]`.
- Updated `backend/engine.py` and `backend/app.py`:
  - Preserved sequential execution by default (`concurrency=1`), added configurable `concurrency` (`1..4`), and added `prepare_resume` + `POST /api/runs/{run_id}/resume` skipping already-recorded `(task_id, model)` rows.
  - Added `GET /api/models?refresh=true`.
- Updated `frontend/src/workbench.tsx`, `frontend/src/analysis.tsx`, and `frontend/src/main.tsx` with concurrency selection, run resume button for `interrupted`/`failed` runs, and live discovery refresh (`?refresh=true`).
- Added unit/API tests in `tests/test_adapters.py` and `tests/test_api.py` (`46 passed`), rebuilt Docker (`docker compose -p junctionsight up --build -d`), confirmed data persistence across restart (`33 scenes, 2 datasets, 281 tasks, 6 runs, 78 rows`), and completed paired 4-task live evaluation `run-0561b5c26c1d` (`gemini/gemini-3.1-flash-lite` `1/4`, `0` errors; `groq/qwen/qwen3.8-27b` `1/4`, `0` errors; `comparison.comparable=true`).

## Docker startup permission fix
Built the image from a clean main checkout with umask 077 and mode-0600 Python files. The runtime stage now grants read access to shipped backend, sample and frontend files and traversal access to their directories. Started the default container command as UID 999 with a fresh database and verified the dashboard, static assets, OpenAPI schema, sample PNG and all 257 tasks. The offline backend suite passed all 46 tests with two dependency deprecation warnings.
