# Project status · initial backup
The backend implements deterministic traffic scenes, validated tasks, live adapter discovery, scoring, SQLite storage, API routes and report export. The user interface is under construction. Provider checks are in docs/provider-checks.json. Both provider integrations have performed image probes; this is distinct from a completed traffic benchmark.

Backend checkpoint: 35 tests passed. Frontend production build failed because src/main.tsx was missing at this checkpoint. Docker, API integration tests, the portable sample, benchmark findings and end-to-end browser evidence still require validation. No walkthrough video has been recorded.

## Sample benchmark milestone
Generated 30 scenes and 257 validated tasks. Gemini and Groq each attempted the same 18 tasks. Gemini produced 12 matches and one rate-limit error; Groq produced one match and 16 rate-limit errors. The separate offline baseline matched two answers. samples/manifest.json lists the runs and dataset.
