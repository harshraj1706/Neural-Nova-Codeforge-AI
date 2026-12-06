# JunctionSight AI · agent handoff

Neural Nova is building an Innodata Track 2 prototype to measure how multimodal models read synthetic traffic intersections. A wrong count, signal or obstruction can invalidate downstream transportation research. The guide calls for runnable code, generated tasks and findings, evidence and failures, a design explanation and an end-to-end video. The idea deck motivates the automated generator and evaluation dashboard. The implementation excludes repository coding challenges.

## Repository map

| Path | Responsibility |
|---|---|
| backend/scenes.py and tasks.py | Seeded Pillow rendering, private geometry, evidence validation and objective references |
| backend/providers.py and adapters.py | Curl transport, discovery, image probes, inference and a simulated baseline |
| backend/store.py, engine.py and app.py | SQLite, deterministic selection, background evaluations, API and static UI |
| backend/scoring.py and reports.py | Normalization, accuracies, set metrics, comparisons and downloadable findings |
| frontend/src | TypeScript contracts (`data.ts`), shared UI (`ui.tsx`), 9 dashboard views (`workbench.tsx`, `analysis.tsx`), entrypoint (`main.tsx`), styles (`styles.css`) |
| frontend/tests and tests | Frontend Node tests (`data.test.ts`), backend unit & FastAPI integration tests (`test_*.py`) |
| scripts/sample.py | Reproducible submission sample builder |
| docs/evidence | Automated validation and execution logs |
| Dockerfile and compose.yaml | Single-worker service with persistent storage |

## Resume

Work continues on branch `antigravity/continuation` (branched from `main` at `0095f91`). Read `PROJECT_STATUS.md` and `NEXT_STEPS.md` for the latest completed milestone and open items. Run the commands in `docs/DEVELOPMENT_GUIDE.md` from the repository root (`python -m pytest -q`, `npm --prefix frontend test`, `npm --prefix frontend run build`). For local live inference with `.env`, pass `--env-file .env` to `uvicorn` or export credentials into the server environment rather than modifying `backend/providers.py`.

Maintain seed determinism, versioned packages, per-attempt records and the boundary between private references and model prompts. Preserve the verified curl integration. Gemini receives a direct key as a server-side header; Groq receives a bearer key (or cloud-proxy placeholder) restricted to `api.groq.com`. Model discovery performs a real image probe and can consume quota. Never infer billing tier from a successful call. No key belongs in frontend state, exports, or Git. See `AGENTS.md` and `docs/ANTIGRAVITY_SETUP.md` for checkout and security practices.
