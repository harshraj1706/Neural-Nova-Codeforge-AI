# Next steps
1. Complete frontend/src/main.tsx and styles, wire the nine views to the API and run npm --prefix frontend run build.
2. Test FastAPI dataset creation, task validation, offline evaluation, report downloads and database restoration.
3. Generate the submission samples with python -m scripts.sample --db /tmp/junction-submission --output samples --live. Check matched task IDs, errors and category findings.
4. Verify the UI and Docker Compose startup, update status and evidence, and record the walkthrough using docs/demo-script.md.

The sample campaign above is complete. Reuse samples/ for integration testing. Validate UI, database restoration and Docker against these recorded results.
