# Next steps
1. Enable Chrome remote debugging (`chrome://inspect/#remote-debugging`) and run full browser end-to-end verification across all nine views (`Overview`, `Dataset Generator`, `Task Factory`, `Task Explorer`, `Model Evaluation`, `Analytics`, `Model Comparison`, `Reports`, `Settings`) against `uvicorn --env-file .env backend.app:app --host 127.0.0.1 --port 3000`.
2. Start Docker Desktop / Docker Linux engine and verify `docker compose up --build`, healthcheck (`/openapi.json`), and persistent `junction-data` volume restoration.
3. Optionally evaluate a rate-limit-paced live sample (accounting for Groq's 8,000 TPM image-token limit) in a separate data directory without overwriting verified `samples/` unless reviewed.
4. Record the five-minute submission walkthrough following `docs/demo-script.md` and capture screenshots/metrics for `docs/submission.md`.
