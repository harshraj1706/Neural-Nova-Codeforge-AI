# Local development

Use Python 3.12, curl, Node 24 and npm. From the repository root:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
npm --prefix frontend ci
python -m pytest -q
npm --prefix frontend run build
python -m uvicorn backend.app:app --port 3000
```

For frontend iteration use the Vite dev server and its API proxy as configured in frontend/vite.config.js. Docker installation uses `docker compose up --build` and a named data volume. Stop with `docker compose down`. Inspect docs/API_DOCUMENTATION.md for the offline smoke workflow. The Python pins are in requirements.txt and the complete frontend resolution in frontend/package-lock.json. Keep sample regeneration in a fresh output directory until results have been reviewed.
