# Next steps
1. Open `http://127.0.0.1:3000` in Google Chrome (or enable `chrome://inspect/#remote-debugging` for automated Chrome DevTools) to visually click through all nine views (`Overview`, `Dataset Generator`, `Task Factory`, `Task Explorer`, `Model Evaluation`, `Analytics`, `Model Comparison`, `Reports`, `Settings`) against the running Docker container.
2. Optionally inspect outbound Gemini connectivity from inside Docker if live Gemini inference in the container is needed (`groq/qwen/qwen3.8-27b` already succeeds inside Docker within its 8,000 TPM limit).
3. Record the five-minute submission walkthrough following `docs/demo-script.md` and capture screenshots/metrics for `docs/submission.md`.
