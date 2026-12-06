# Architecture

A local browser talks to FastAPI over the same origin. React/Vite handles the researcher interface. Python/Pillow renders deterministic images from structured scenes. FastAPI stores the image and metadata together in SQLite, validates generated questions and queues evaluations in a single background worker. Curl performs outbound provider requests through the inherited network configuration. The private reference is available to the scorer and researcher only. See [design and data flow](docs/architecture.md).

| SQLite table | Key | Stored content |
|---|---|---|
| scenes | id | Scene metadata JSON and lossless PNG |
| datasets | id | Version, seed, creation time and ordered scene IDs |
| tasks | id | Scene FK and validated task JSON |
| runs | id | Dataset FK, model IDs, selected task IDs and progress |
| results | run_id, task_id, model | Attempt details and sanitized errors |

Foreign keys are enabled per connection. WAL and short transactions protect incremental results. Run one Uvicorn process per database. Restart marks queued or running records interrupted and preserves completed attempts. Packaged samples can initialize an empty database.
