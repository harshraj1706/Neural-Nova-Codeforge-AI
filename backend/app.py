"""JunctionSight research workbench, served by a single local API worker."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import adapters
from .engine import create_dataset, create_tasks, execute_run, prepare_resume, prepare_run
from .reports import render_report
from .scoring import summarize
from .store import Store

ROOT = Path(__file__).resolve().parents[1]


class DatasetRequest(BaseModel):
    seed: int = Field(ge=0, le=2147483000)
    count: int = Field(ge=1, le=100)


class RunRequest(BaseModel):
    dataset_id: str
    models: list[str] = Field(min_length=1, max_length=4)
    limit: int = Field(default=12, ge=1, le=300)
    concurrency: int | None = Field(default=None, ge=1, le=4)


def _validate_models(models: list[str]):
    if len(set(models)) != len(models):
        raise HTTPException(422, "Select each model once.")
    if models != [adapters.OFFLINE]:
        available = {m["model"] for m in adapters.discover() if m["available"]}
        if not set(models) <= available:
            raise HTTPException(422, "Select an available image model or the offline baseline.")


def create_app(directory=None, samples=None):
    @asynccontextmanager
    async def lifespan(app):
        store = Store(directory or os.environ.get("JUNCTION_DATA_DIR", ROOT / "data"))
        store.initialize_samples(samples if samples is not None else ROOT / "samples")
        # Partial results survive process restarts. Do not repeat billable requests.
        with store.connect() as db:
            for run in store.records("runs"):
                if run["status"] in ("running", "queued"):
                    run["status"] = "interrupted"
                    db.execute("UPDATE runs SET doc=? WHERE id=?", (json.dumps(run), run["id"]))
        app.state.store = store
        with ThreadPoolExecutor(max_workers=1, thread_name_prefix="benchmark") as executor:
            app.state.executor = executor
            yield

    app = FastAPI(title="JunctionSight AI", version="1.0", lifespan=lifespan)

    @app.exception_handler(KeyError)
    async def missing(request, exc):
        return JSONResponse({"detail": "The requested record does not exist."}, status_code=404)

    @app.get("/api/state")
    def state():
        return app.state.store.state()

    @app.get("/api/models")
    def models(refresh: bool = False):
        return {"models": adapters.discover(force=refresh)}

    @app.post("/api/datasets", status_code=201)
    def generate(body: DatasetRequest):
        return create_dataset(app.state.store, body.seed, body.count)

    @app.post("/api/datasets/{dataset_id}/tasks")
    def factory(dataset_id: str):
        return create_tasks(app.state.store, dataset_id)

    @app.get("/api/scenes/{scene_id}/image")
    def image(scene_id: str):
        return Response(app.state.store.png(scene_id), media_type="image/png")

    @app.get("/api/scenes/{scene_id}")
    def metadata(scene_id: str):
        return app.state.store.one("scenes", scene_id)

    @app.post("/api/runs", status_code=202)
    def evaluate(body: RunRequest):
        store = app.state.store
        _validate_models(body.models)
        try:
            run = prepare_run(store, body.dataset_id, body.models, body.limit, body.concurrency)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        app.state.executor.submit(execute_run, store, run["id"])
        return run

    @app.post("/api/runs/{run_id}/resume", status_code=202)
    def resume(run_id: str):
        store = app.state.store
        existing = store.one("runs", run_id)
        _validate_models(existing["models"])
        try:
            run = prepare_resume(store, run_id)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        app.state.executor.submit(execute_run, store, run["id"])
        return run

    @app.get("/api/runs/{run_id}")
    def results(run_id: str):
        store = app.state.store
        run = store.one("runs", run_id)
        rows = store.results(run_id)
        return {"run": run, "rows": rows, "metrics": summarize(rows)}

    @app.get("/api/runs/{run_id}/report.{fmt}")
    def report(run_id: str, fmt: Literal["csv", "json", "md"]):
        store = app.state.store
        run = store.one("runs", run_id)
        content = render_report(run, store.results(run_id), fmt)
        return Response(content, media_type={"csv": "text/csv", "md": "text/markdown", "json": "application/json"}[fmt],
                        headers={"Content-Disposition": f'attachment; filename="{run_id}.{fmt}"'})

    dist = ROOT / "frontend/dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return app


app = create_app()
