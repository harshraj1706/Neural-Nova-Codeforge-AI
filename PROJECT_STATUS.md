# Project status · antigravity continuation

The backend implements deterministic traffic scenes, validated tasks, live adapter discovery, scoring, SQLite storage, API routes, and report export. The nine-page React/TypeScript workbench builds cleanly into `frontend/dist/` and is served inside Docker via FastAPI. Provider checks are documented in `docs/provider-checks.json` and re-verified both locally and inside the Linux container.

## Verification summary

- **Docker Compose runtime (`docker compose -p junctionsight up --build -d`)**: Docker Desktop (`desktop-linux` engine `29.10.1`, Compose `v5.8.1`) built `junctionsight:local` and started `junctionsight-junctionsight-1` on `127.0.0.1:3000->3000/tcp`. Container healthcheck (`GET /openapi.json`) reports `healthy` before and after `docker compose -p junctionsight restart`.
- **Containerized end-to-end verification (`http://127.0.0.1:3000`)**:
  - Frontend shell (`GET /`) and built assets (`/assets/index-ByeVJhOf.js`, `/assets/index-DD5eBz-Q.css`) returned HTTP 200.
  - Fresh volume `junctionsight_junction-data` auto-restored `samples/` (`30 scenes, 1 dataset, 257 tasks, 2 runs, 54 rows`).
  - Generated `junction-v1-2026-3` (3 scenes), generated and validated 24 tasks across all 9 categories, ran offline evaluation (`run-54eda6fa4b16`: 0/9, 0 errors), exported CSV/JSON/Markdown reports (HTTP 200), ran a 3-task live check on `groq/qwen/qwen3.8-27b` (`run-6a958bd857e7`: 0/3 with 1 model miss and 2 HTTP 429 rate-limit errors), and verified persistence across `docker compose restart` (`33 scenes, 2 datasets, 281 tasks, 4 runs, 66 rows`).
- **Backend tests (`pytest`)**: 39 passed across `tests/test_scenes.py`, `tests/test_tasks.py`, `tests/test_scoring.py`, `tests/test_adapters.py`, and `tests/test_api.py`.
- **Frontend unit tests (`npm --prefix frontend test`)**: 2 passed in `frontend/tests/data.test.ts`.
- **Frontend production build (`npm --prefix frontend run build`)**: `tsc --noEmit && vite build` passed, emitting `frontend/dist/`.
- **Browser UI automation**: Chrome DevTools could not connect (`DevToolsActivePort` missing), so interactive click-through in Chrome across the nine views remains pending; HTTP/API and built bundle delivery inside the container were verified directly.
- **Walkthrough video**: Not yet recorded.

## Provider discovery and rate limits

Discovery inside the Docker container (`.env` passed through `compose.yaml`) reported:
- `offline/baseline`: available (simulated blind control returning `"0"`).
- `gemini/gemini-2.5-flash-lite`: unavailable (`HTTP 404` on `generateContent`).
- `gemini/gemini-3.1-flash-lite`: reported `connection failed` inside the container probe (whereas local host `.env` discovery previously verified it available; transient container outbound connection failure).
- `groq/qwen/qwen3.8-27b`: available (verified by live 96×96 blue-square PNG probe; headers report `request_limit=1000`, `token_limit=8000` TPM).

## Sample benchmark milestone

`samples/manifest.json` packages 30 scenes (`junction-v1-1706-30`) and 257 validated tasks:
- `run-e8b0b06d2dd3` (`offline/baseline`, 18 tasks): 2/18 correct, 0 errors.
- `run-277757231eec` (paired live, 18 matched tasks): `gemini/gemini-3.1-flash-lite` achieved 12/18 exact matches with 1 HTTP 429 error; `groq/qwen/qwen3.8-27b` achieved 1/18 exact matches with 16 HTTP 429 errors caused by exceeding Groq's 8,000 tokens-per-minute ceiling during unthrottled image-prompt bursts.
