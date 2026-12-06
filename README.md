# JunctionSight AI

### By Neural Nova

An AI-powered Visual Task Factory for evaluating
the visual reasoning capabilities of AI models.

## Hackathon
Innodata Frontier AI Hackathon 2026

## Selected Track
Track 2 – Visual Problem & Model Evaluation

## Core Features
- Synthetic visual scene generation
- Automated visual question generation
- Independent ground-truth generation
- Visual answer validation
- AI model evaluation
- Benchmark report generation

## Technology Stack
- Python
- FastAPI
- Google Gemini
- Groq Vision Models
- Pillow
- React
- Docker

## Project Status
See [PROJECT_STATUS.md](PROJECT_STATUS.md) for current checks, live-provider evidence and limitations.

## Backend provider configuration

`backend/providers.py` provides server-side Python clients for Gemini content
generation and Groq chat completions. The server needs Python and curl.
Configure credentials in the server
environment. Keep key values out of source files and frontend configuration.

- **Gemini** reads `GEMINI_API_KEY` from a secret-backed environment variable
  and sends it in the `x-goog-api-key` header to
  `generativelanguage.googleapis.com`.
- **Groq** uses the process value of `GROQ_API_KEY` as a bearer credential for
  `api.groq.com`. In Codex Cloud, the HTTP secret binding injects a placeholder
  and the outbound proxy substitutes the key for matching HTTPS requests. Keep
  the inherited HTTPS proxy and CA settings so that substitution can occur.

Importing the clients requires no credentials. Handle `ProviderUnavailable`
when calling either client. Evaluation records retain provider errors, so a failed request can be inspected and counted in the report.

## Run the application

From the repository root, with Docker and Compose v2 installed:

```sh
docker compose up --build
```

Open **http://localhost:3000** for the dashboard or **http://localhost:3000/docs** for the interactive API. The named volume `junction-data` stores datasets and evaluation runs. `docker compose down` stops the application and preserves the volume.

In a managed build environment that intercepts TLS, mount its trusted CA bundle during the build. For example, on Codex Cloud with the system CA bundle:

```sh
docker build --secret id=build_ca,src=/etc/ssl/certs/ca-certificates.crt -t junctionsight:local .
docker compose up --no-build
```

The stack supports an offline demonstration. For live inference in Codex Cloud, the host Python workflow below inherits the configured HTTPS proxy, CA trust and provider bindings. Passing a proxy placeholder to a container only works if that container can also reach the configured proxy and trust its CA.

### Local Python and Node

The development workflow uses Python 3.12, curl and Node 24 with npm. Run from the repository root:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
python -m uvicorn backend.app:app --host 127.0.0.1 --port 3000
```

The FastAPI process serves the production frontend from `frontend/dist`. Set `JUNCTION_DATA_DIR` to select another local storage directory. Provide any live credentials through the server environment or its secret manager. `.env.example` documents the names. No credentials are needed to run the offline tests:

```sh
python -m pytest -q
```

## Try the factory

1. Open **Dataset Generator**, choose a seed and generate a small set of intersections.
2. In **Task Factory**, generate the tasks. In **Task Explorer**, read a question against its image, then inspect the answer and derivation.
3. In **Model Evaluation**, choose a dataset and an available model. Use the offline baseline to exercise the interface without external inference.
4. Inspect the completed run in **Analytics** and **Model Comparison**. Use one task set for a paired comparison.
5. In **Reports**, download individual predictions as CSV or JSON and the readable run report.

## Submission materials

| Deliverable | Where to look |
| --- | --- |
| Runnable pipeline and API | This setup guide, [API guide](docs/api.md) and the interactive OpenAPI page |
| Sample imagery, tasks and outputs | [Sample bundle](samples/) and the task explorer |
| Validation evidence and limitations | [Project status](PROJECT_STATUS.md), [implementation log](IMPLEMENTATION_LOG.md), tests and saved run reports |
| Technical explanation | [Architecture](docs/architecture.md), [scene rules](docs/scenes.md), [task derivation](docs/tasks.md), [provider adapters](docs/providers.md) and [evaluation methodology](docs/methodology.md) |
| Walkthrough and presentation | [Five-minute recording script](docs/demo-script.md) and [slide-by-slide content](docs/submission.md) |

The prototype evaluates synthetic research scenes. Transfer to traffic-camera footage and real traffic operations would require separate data, validation and safety review.

For another coding agent start with [the handoff](docs/AI_HANDOFF.md), [Antigravity setup](docs/ANTIGRAVITY_SETUP.md) and [current validation status](PROJECT_STATUS.md).
