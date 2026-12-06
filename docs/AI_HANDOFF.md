# JunctionSight AI · agent handoff

Neural Nova is building an Innodata Track 2 prototype to measure how multimodal models read synthetic traffic intersections. A wrong count, signal or obstruction can invalidate downstream transportation research. The guide calls for runnable code, generated tasks and findings, evidence and failures, a design explanation and an end-to-end video. The idea deck motivates the automated generator and evaluation dashboard. The implementation excludes repository coding challenges.

## Repository map

| Path | Responsibility |
|---|---|
| backend/scenes.py and tasks.py | Seeded Pillow rendering, private geometry, evidence validation and objective references |
| backend/providers.py and adapters.py | Curl transport, discovery with transient retry, token-aware TPM pacer, bounded 429 backoff, and offline baseline |
| backend/store.py, engine.py and app.py | SQLite, deterministic selection, sequential/configurable background evaluations, interrupted-run resume, API and static UI |
| backend/scoring.py and reports.py | Normalization, accuracies, set metrics, comparisons and downloadable findings |
| frontend/src | TypeScript contracts (`data.ts`), shared UI (`ui.tsx`), 9 dashboard views (`workbench.tsx`, `analysis.tsx`), entrypoint (`main.tsx`), styles (`styles.css`) |
| frontend/tests and tests | Frontend Node tests (`data.test.ts`), backend unit & FastAPI integration tests (`test_*.py`) |
| scripts/sample.py | Reproducible submission sample builder |
| docs/evidence | Automated validation and execution logs |
| Dockerfile and compose.yaml | Single-worker service with persistent storage |

## Resume

Work is stabilized on branch `antigravity/continuation`. Read `PROJECT_STATUS.md` and `NEXT_STEPS.md` for the latest verification results and remaining manual walkthrough items. Run `python -m pytest -q`, `npm --prefix frontend test`, and `npm --prefix frontend run build` from the repository root, or run via Docker (`docker compose -p junctionsight up --build -d`). For local Uvicorn live inference with `.env`, pass `--env-file .env` rather than modifying `backend/providers.py`.

Maintain seed determinism, versioned packages, per-attempt records and the boundary between private references and model prompts. Preserve `backend/providers.py` curl stdin transport and hostname restrictions. Pacing defaults (`JUNCTION_GROQ_TPM=7200`, `JUNCTION_GROQ_INTERVAL_S=12.0`, `JUNCTION_MAX_RETRIES=3`, `JUNCTION_EVAL_CONCURRENCY=1`) keep Groq Qwen Vision within its `8,000` TPM ceiling while recording any remaining provider errors honestly. No key belongs in frontend state, exports, or Git.
