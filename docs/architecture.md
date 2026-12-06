# Design and assumptions

JunctionSight measures how well a multimodal model reads a synthetic intersection. A transportation researcher could use these tasks to screen models before choosing one for a larger traffic-monitoring study. A queue undercount can conceal congestion. Confusing an obstruction with a queued vehicle can make a blocked approach look usable.

## Data flow

```mermaid
flowchart LR
    A[Seed and dataset size] --> B[Procedural scene specification]
    B --> C[Pillow renderer]
    B --> D[Task and reference derivation]
    C --> E[Evidence validation]
    D --> E
    E --> F[Validated task package]
    F -->|PNG and instruction| G[Model adapter]
    G --> H[Raw prediction and timing]
    F -->|Private reference| I[Scoring]
    H --> I
    I --> J[SQLite records]
    J --> K[Dashboard and exports]
```

### Reproducible input

The scene specification records layout, inbound approaches, vehicles and their positions, lane blockages and signal colors. A seed reproduces a scene with the same generator version and dependencies. The renderer makes the scene the model sees. Re-running the generator at the same seed helps distinguish a model change from an input change. Fixing the image does not ensure deterministic responses from an external service.

### Independent references

The generator establishes an answer from scene fields and explicit rules. A task package associates this answer with evidence such as a lane, a signal or a vehicle's bounds. Validation checks task structure and evidence before evaluation. The evaluator hands the adapter only image bytes and question text. Researchers can inspect the reference in the dashboard. Model-independent reference derivation prevents circular grading; visual review and regression tests still matter because the renderer and reference logic can share a mistaken convention.

### Persistence and service boundary

FastAPI serves the benchmark API and the built React application. Run state and observations persist in SQLite under `JUNCTION_DATA_DIR`. A named Docker volume preserves work across container restarts. A single Uvicorn worker is the supported local prototype setup. This is an operator workspace for a trusted machine. Exposing it to multiple untrusted users would require authentication, access controls and per-user quotas. The Compose port is bound to the host's loopback interface.

### Provider access

Each live adapter discovers available models and uses an image request to check vision access. Model visibility, a successful authentication check and a successful image request answer different questions. Cloud delivery uses a direct Gemini environment variable and a Groq proxy credential restricted to `api.groq.com`. The existing curl transport sends request configuration over stdin, uses HTTPS, and supplies sanitized errors. The browser receives run records and public provider status. The offline baseline demonstrates storage, scoring and export without requiring a provider account.

### Interpretation

Approach, lane and signal conventions belong to the synthetic world. Findings apply to the tested image family, selected task IDs, model version and evaluation time. Pixel-perfect layouts, a single viewpoint and schematic vehicles limit transfer to camera footage. Tasks drawn from one scene share evidence, so a large task count can overstate the amount of independent visual variation. Report distinct scene counts, scene seeds, errors and per-category sample sizes alongside accuracy. Use the same tasks in a comparison and look at the actual incorrect responses before generalizing.
