# Local operator API

FastAPI serves its OpenAPI schema at /openapi.json and interactive documentation at /docs. Requests accept JSON; validation errors use 422 and unknown records return 404.

| Method and route | Input | Response |
|---|---|---|
| GET /api/state | none | datasets, scenes, tasks, runs, rows and settings |
| POST /api/datasets | {"seed":1706,"count":3} | 201 dataset including ordered scene_ids; repeatable for identical seed/count |
| POST /api/datasets/{id}/tasks | none | dataset_id and task_count |
| GET /api/scenes/{id}/image | none | image/png |
| GET /api/scenes/{id} | none | private scene metadata for inspection |
| GET /api/models | none | models with model, provider, available and detail; discovery can use provider quota |
| POST /api/runs | {"dataset_id":"junction-v1-1706-3","models":["offline/baseline"],"limit":8} | 202 run with id, status, task_ids, completed and total |
| GET /api/runs/{id} | none | run, rows, metrics |
| GET /api/runs/{id}/report.{fmt} | csv, json or md extension | downloadable report |

Generate tasks before submitting a run. Poll the run until completed, failed or interrupted. A completed run may contain provider errors. Researchers can see private metadata in this local workspace; the adapter builds an independent request for each model.
