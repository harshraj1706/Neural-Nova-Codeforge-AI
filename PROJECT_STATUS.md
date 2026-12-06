# Project status · antigravity continuation

The backend implements deterministic traffic scenes, validated tasks, live adapter discovery, scoring, SQLite storage, API routes, and report export. The nine-page React/TypeScript workbench is now implemented and builds cleanly into `frontend/dist/`. Provider checks are documented in `docs/provider-checks.json` and re-verified locally with `.env`.

## Verification summary

- **Backend tests (`pytest`)**: 39 passed across `tests/test_scenes.py`, `tests/test_tasks.py`, `tests/test_scoring.py`, `tests/test_adapters.py`, and `tests/test_api.py` (covering sample restoration into fresh SQLite, dataset/task generation, `validate_task` revalidation, pixel-identical and task-identical reproducibility across all 30 scenes and 257 tasks in `samples/`, offline run polling, CSV/JSON/Markdown report downloads, and interrupted-run recovery on restart).
- **Frontend unit tests (`npm --prefix frontend test`)**: 2 passed in `frontend/tests/data.test.ts`.
- **Frontend production build (`npm --prefix frontend run build`)**: `tsc --noEmit && vite build` passed, emitting `frontend/dist/`.
- **Docker Compose validation (`docker compose config --quiet`)**: Passed (Docker CLI 29.7.2, Compose v5.4.0). Live container build and `docker compose up` were not executed because the Docker Linux engine daemon (`dockerDesktopLinuxEngine`) was not running on this host.
- **Browser end-to-end testing**: Not yet completed. Chrome DevTools could not connect (`DevToolsActivePort` missing), so live browser interaction across all nine rendered views remains pending.
- **Walkthrough video**: Not yet recorded.

## Provider discovery and rate limits

Local discovery with `.env` credentials (`backend/providers.py` preserved unchanged) reproduced the findings in `docs/provider-checks.json`:
- `offline/baseline`: available (simulated blind control returning `"0"`).
- `gemini/gemini-2.5-flash-lite`: unavailable (`HTTP 404` on `generateContent`).
- `gemini/gemini-3.1-flash-lite`: available (verified by live 96×96 blue-square PNG probe).
- `groq/qwen/qwen3.8-27b`: available (verified by live probe; response headers report `request_limit=1000`, `token_limit=8000` TPM).

## Sample benchmark milestone

`samples/manifest.json` packages 30 scenes (`junction-v1-1706-30`) and 257 validated tasks:
- `run-e8b0b06d2dd3` (`offline/baseline`, 18 tasks): 2/18 correct, 0 errors.
- `run-277757231eec` (paired live, 18 matched tasks): `gemini/gemini-3.1-flash-lite` achieved 12/18 exact matches with 1 HTTP 429 error; `groq/qwen/qwen3.8-27b` achieved 1/18 exact matches with 16 HTTP 429 errors caused by exceeding Groq's 8,000 tokens-per-minute ceiling during unthrottled image-prompt bursts (~1,341 tokens on the initial request).
