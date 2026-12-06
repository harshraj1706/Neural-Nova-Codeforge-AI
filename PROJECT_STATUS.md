# Project status · antigravity continuation

The backend implements deterministic traffic scenes, validated tasks, live adapter discovery with transient catalog retry, token-aware rate-limit pacing, bounded exponential backoff with jitter on HTTP 429, configurable evaluation concurrency (sequential default), resumable interrupted runs, scoring, SQLite storage, API routes, and report export. The nine-page React/TypeScript workbench builds cleanly into `frontend/dist/` and is served inside Docker at `http://127.0.0.1:3000/`.

## Verification summary

- **Backend tests (`python -m pytest -q`)**: `46 passed` across `tests/test_scenes.py`, `tests/test_tasks.py`, `tests/test_scoring.py`, `tests/test_adapters.py`, and `tests/test_api.py` (including token-aware pacer, bounded HTTP 429 retry backoff, non-retryable 404 handling, catalog retry on transient failure, force-refresh discovery, parallel concurrency, interrupted-run resume without repeating completed rows, and full pixel/task reproducibility across all 30 scenes and 257 tasks in `samples/`).
- **Frontend unit tests (`npm --prefix frontend test`)**: `2 passed` in `frontend/tests/data.test.ts`.
- **Frontend production build (`npm --prefix frontend run build`)**: `tsc --noEmit && vite build` passed (`frontend/dist/`).
- **Docker Compose runtime (`docker compose -p junctionsight up --build -d`)**:
  - Container `junctionsight-junctionsight-1` (`junctionsight:local`) running and `healthy` on `127.0.0.1:3000->3000/tcp`.
  - Built frontend assets (`GET /`, JS, CSS) and OpenAPI healthcheck (`GET /openapi.json`) return `200 OK`.
  - Volume `junctionsight_junction-data` persisted all `33` scenes, `2` datasets, `281` tasks, `6` runs, and `78` attempt rows across rebuild and `docker compose -p junctionsight restart`.
- **Browser UI automation**: Chrome DevTools could not connect (`DevToolsActivePort` missing), so manual/interactive click-through in a live Chrome window remains pending; all HTTP/API contracts used by the nine views were verified directly against the running container.
- **Walkthrough video**: Not yet recorded (script in `docs/demo-script.md`).

## Real model evaluation results (Docker container)

### 1. Discovery inside container (`GET /api/models?refresh=true`)
- `offline/baseline`: `available: true` (simulated control returning `"0"`).
- `gemini/gemini-2.5-flash-lite`: `available: false` (`HTTP 404` on `generateContent`).
- `gemini/gemini-3.1-flash-lite`: `available: true` (verified by 96×96 blue-square PNG probe).
- `groq/qwen/qwen3.8-27b`: `available: true` (verified by PNG probe; headers report `request_limit=1000`, `token_limit=8000` TPM).

### 2. Controlled paired live run (`run-0561b5c26c1d`, `junction-v1-2026-3`, `limit=4`, `concurrency=1`)
Evaluated on identical tasks (`scene-2028:counting`, `scene-2027:identification`, `scene-2028:lane_occupancy`, `scene-2026:obstruction`) with `comparison.comparable = true`:
- **`gemini/gemini-3.1-flash-lite`**: `1/4` (`25.0%`), `0` errors (`0.0%` error rate), mean latency `5,909 ms`.
  - Exact match on `scene-2026:obstruction` (`["west"]`).
  - Misses: `scene-2028:counting` (`2` vs `4`), `scene-2027:identification` (`{"motorcycle"}` invalid JSON object syntax vs `"motorcycle"`), `scene-2028:lane_occupancy` (`{"vehicles": 3, "barrier": "absent"}` vs `{"vehicles": 4, "barrier": "absent"}`).
- **`groq/qwen/qwen3.8-27b`**: `1/4` (`25.0%`), `0` errors (`0.0%` error rate), mean latency `12,392 ms` (including token-aware TPM pacing).
  - Exact match on `scene-2026:obstruction` (`["west"]`).
  - Misses: `scene-2028:counting` (`3` vs `4`), `scene-2027:identification` (`{"vehicle_type": "car"}` wrong class + wrong format vs `"motorcycle"`), `scene-2028:lane_occupancy` (`{"vehicles": 5, "barrier": "present"}` vs `{"vehicles": 4, "barrier": "absent"}`).
- Reports exported cleanly for `run-0561b5c26c1d` (`CSV`: 4,332 B, `JSON`: 10,337 B, `MD`: 4,728 B).

### 3. Packaged sample campaign (`samples/manifest.json`)
- `30` scenes (`junction-v1-1706-30`), `257` validated tasks, `54` stored attempts across `run-e8b0b06d2dd3` (`offline/baseline`: `2/18`) and `run-277757231eec` (pre-pacing burst: `gemini/gemini-3.1-flash-lite` `12/18` with `1` HTTP 429; `groq/qwen/qwen3.8-27b` `1/18` with `16` HTTP 429s).

## Known limitations
- Synthetic top-down schematic intersections do not measure generalization to real traffic-camera footage.
- Groq's `8,000` TPM ceiling limits live image throughput to ~4–5 requests/minute (`JUNCTION_GROQ_INTERVAL_S=12.0` default); transient container network stalls can still surface after bounded retries (`3` retries max) and are recorded honestly as provider errors.
- Small 4-task controlled comparisons demonstrate pipeline comparability and failure modes but do not establish general model rankings.
- Live Chrome DevTools DOM click-through and walkthrough video recording remain manual operator steps on this host.

## Submission checklist
- [x] Deterministic scene generation & lossless PNG validation (`backend/scenes.py`)
- [x] Nine-category visual task generation & independent ground-truth validation (`backend/tasks.py`)
- [x] Server-side provider adapters with pacing, backoff, and no leaked credentials (`backend/providers.py`, `backend/adapters.py`)
- [x] Nine-view React/TypeScript workbench & production bundle (`frontend/src/`, `frontend/dist/`)
- [x] Automated offline test suite (`46` backend pytest + `2` frontend Node tests)
- [x] Packaged 30-scene / 257-task reproducible sample bundle (`samples/`)
- [x] Docker Compose build, healthcheck, persistent SQLite volume, and live paired benchmark (`run-0561b5c26c1d`)
- [ ] Manual browser walkthrough & 5-minute video recording (`docs/demo-script.md`)

Docker startup was also verified from a restrictive checkout. The non-root process served 30 bundled scenes and 257 tasks on first launch.
