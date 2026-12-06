"""Offline integration tests for FastAPI lifecycle, sample restoration, runs, and exports."""
import csv
import io
import json
import time
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageChops
from fastapi.testclient import TestClient

from backend import adapters
from backend.app import ROOT, create_app
from backend.scenes import make_scene, render_scene, validate_scene
from backend.scoring import summarize
from backend.store import Store
from backend.tasks import make_tasks, validate_task


def test_sample_restoration_and_static_ui(tmp_path):
    app = create_app(directory=tmp_path, samples=ROOT / "samples")
    with TestClient(app) as client:
        state = client.get("/api/state").json()
        assert len(state["scenes"]) == 30
        assert len(state["datasets"]) == 1
        assert state["datasets"][0]["id"] == "junction-v1-1706-30"
        assert len(state["tasks"]) == 257
        assert len(state["runs"]) == 2
        assert len(state["rows"]) == 54

        # Verify restored image and report export match saved sample run.
        png = client.get("/api/scenes/scene-1706/image")
        assert png.status_code == 200
        assert png.headers["content-type"] == "image/png"
        assert png.content[:8] == b"\x89PNG\r\n\x1a\n"

        report = client.get("/api/runs/run-277757231eec/report.json")
        assert report.status_code == 200
        exported = report.json()
        assert len(exported["records"]) == 36
        assert exported["metrics"]["comparison"]["comparable"] is True

        # Production frontend bundle is served at / when built.
        if (ROOT / "frontend" / "dist" / "index.html").exists():
            index = client.get("/")
            assert index.status_code == 200
            assert "JunctionSight AI" in index.text


def test_dataset_tasks_offline_run_and_reports(tmp_path, monkeypatch):
    monkeypatch.setattr(adapters, "discover", lambda: [adapters.OFFLINE_ENTRY.copy()])
    app = create_app(directory=tmp_path, samples=tmp_path / "no-samples")
    with TestClient(app) as client:
        # Unknown record returns 404.
        assert client.get("/api/scenes/missing").status_code == 404

        # Generate deterministic dataset and verify idempotency.
        first = client.post("/api/datasets", json={"seed": 1042, "count": 3})
        assert first.status_code == 201
        ds = first.json()
        assert ds["id"] == "junction-v1-1042-3"
        assert ds["scene_ids"] == ["scene-1042", "scene-1043", "scene-1044"]
        assert client.post("/api/datasets", json={"seed": 1042, "count": 3}).json() == ds

        # Running before task generation returns 422.
        no_tasks = client.post("/api/runs", json={"dataset_id": ds["id"], "models": ["offline/baseline"], "limit": 5})
        assert no_tasks.status_code == 422

        # Generate and validate tasks.
        task_resp = client.post(f"/api/datasets/{ds['id']}/tasks")
        assert task_resp.status_code == 200
        count = task_resp.json()["task_count"]
        assert count >= 18

        # Cross-check stored tasks with validate_task.
        state = client.get("/api/state").json()
        store = Store(tmp_path)
        for task in state["tasks"]:
            stored_task = store.one("tasks", task["id"])
            assert task["image_url"] == f"/api/scenes/{task['scene_id']}/image"
            scene = client.get(f"/api/scenes/{task['scene_id']}").json()
            png = client.get(f"/api/scenes/{task['scene_id']}/image").content
            validate_task(stored_task, scene, png)

        # Reject duplicate model or unavailable model.
        dup = client.post("/api/runs", json={"dataset_id": ds["id"], "models": ["offline/baseline", "offline/baseline"], "limit": 5})
        assert dup.status_code == 422
        unavail = client.post("/api/runs", json={"dataset_id": ds["id"], "models": ["gemini/unknown"], "limit": 5})
        assert unavail.status_code == 422

        # Queue offline run and poll until completed.
        queued = client.post("/api/runs", json={"dataset_id": ds["id"], "models": ["offline/baseline"], "limit": 9})
        assert queued.status_code == 202
        run_id = queued.json()["id"]

        detail = None
        for _ in range(50):
            detail = client.get(f"/api/runs/{run_id}").json()
            if detail["run"]["status"] in ("completed", "failed", "interrupted"):
                break
            time.sleep(0.05)

        assert detail is not None
        assert detail["run"]["status"] == "completed"
        assert detail["run"]["completed"] == 9
        assert len(detail["rows"]) == 9
        assert all(r["mode"] == "offline" for r in detail["rows"])

        # Download CSV, JSON, and Markdown reports.
        csv_res = client.get(f"/api/runs/{run_id}/report.csv")
        assert csv_res.status_code == 200
        rows_csv = list(csv.DictReader(io.StringIO(csv_res.text)))
        assert len(rows_csv) == 9

        json_res = client.get(f"/api/runs/{run_id}/report.json")
        assert json_res.status_code == 200
        assert len(json_res.json()["records"]) == 9

        md_res = client.get(f"/api/runs/{run_id}/report.md")
        assert md_res.status_code == 200
        assert run_id in md_res.text
        assert "offline/baseline" in md_res.text


def test_restart_marks_active_runs_interrupted(tmp_path):
    store = Store(tmp_path)
    with store.connect() as db:
        db.execute("INSERT INTO datasets VALUES (?,?)", ("ds-1", json.dumps({"id": "ds-1", "scene_ids": []})))
        db.execute("INSERT INTO runs VALUES (?,?,?)", (
            "run-stuck", "ds-1", json.dumps({"id": "run-stuck", "dataset_id": "ds-1", "status": "running"})
        ))
    app = create_app(directory=tmp_path, samples=tmp_path / "no-samples")
    with TestClient(app) as client:
        runs = client.get("/api/state").json()["runs"]
        assert runs[0]["id"] == "run-stuck"
        assert runs[0]["status"] == "interrupted"


def test_samples_bundle_is_fully_reproducible_and_valid():
    samples_dir = ROOT / "samples"
    manifest = json.loads((samples_dir / "manifest.json").read_text())
    dataset = manifest["dataset"]
    assert dataset["seed"] == 1706
    assert dataset["count"] == 30
    assert len(dataset["scene_ids"]) == 30

    reproduced_tasks = {}
    for offset, sid in enumerate(dataset["scene_ids"]):
        seed = 1706 + offset
        saved_scene = json.loads((samples_dir / "scenes" / f"{sid}.json").read_text())
        saved_png = (samples_dir / "images" / f"{sid}.png").read_bytes()
        validate_scene(saved_scene)
        assert saved_scene == make_scene(seed)
        with Image.open(BytesIO(saved_png)) as actual, Image.open(BytesIO(render_scene(saved_scene))) as expected:
            assert ImageChops.difference(actual.convert("RGB"), expected.convert("RGB")).getbbox() is None
        for t in make_tasks(saved_scene, saved_png):
            reproduced_tasks[t["id"]] = t

    saved_tasks = json.loads((samples_dir / "tasks.json").read_text())
    assert len(saved_tasks) == 257
    for task in saved_tasks:
        assert task == reproduced_tasks[task["id"]]

    # Verify saved run metrics match summarize() on the stored records.
    offline_rows = json.loads((samples_dir / "runs" / "run-e8b0b06d2dd3.json").read_text())
    live_rows = json.loads((samples_dir / "runs" / "run-277757231eec.json").read_text())
    assert summarize(offline_rows)["correct"] == 2
    live_metrics = summarize(live_rows)
    assert live_metrics["comparison"]["comparable"] is True
    assert live_metrics["by_model"]["gemini/gemini-3.1-flash-lite"]["correct"] == 12
    assert live_metrics["by_model"]["groq/qwen/qwen3.8-27b"]["correct"] == 1


def test_resume_interrupted_run_and_parallel_concurrency(tmp_path, monkeypatch):
    monkeypatch.setattr(adapters, "discover", lambda force=False: [adapters.OFFLINE_ENTRY.copy()])
    app = create_app(directory=tmp_path, samples=tmp_path / "no-samples")
    with TestClient(app) as client:
        ds = client.post("/api/datasets", json={"seed": 3001, "count": 2}).json()
        client.post(f"/api/datasets/{ds['id']}/tasks")
        tasks = client.get("/api/state").json()["tasks"][:5]
        task_ids = [t["id"] for t in tasks]

    # Seed an interrupted run with 2 already-completed results.
    store = Store(tmp_path)
    run_doc = {
        "id": "run-partial", "dataset_id": ds["id"], "models": ["offline/baseline"],
        "mode": "offline", "task_ids": task_ids, "task_set": "test",
        "dataset_version": "1.0", "dataset_seed": 3001, "created_at": "2026-12-06T00:00:00Z",
        "status": "running", "completed": 2, "total": 5, "concurrency": 1,
    }
    with store.connect() as db:
        db.execute("INSERT INTO runs VALUES (?,?,?)", ("run-partial", ds["id"], json.dumps(run_doc)))
        for t in tasks[:2]:
            row = {
                "scene_id": t["scene_id"], "instruction": t["instruction"], "expected": t["expected"],
                "category": t["category"], "difficulty": t["difficulty"], "format": t["format"],
                "model": "offline/baseline", "task_id": t["id"], "prediction": "SENTINEL_EXISTING",
                "correct": False, "latency_ms": 1.0, "tokens": None, "error": None,
                "timestamp": "2026-12-06T00:00:00Z", "run_id": "run-partial", "mode": "offline",
            }
            db.execute("INSERT INTO results VALUES (?,?,?,?)", ("run-partial", t["id"], "offline/baseline", json.dumps(row)))

    app2 = create_app(directory=tmp_path, samples=tmp_path / "no-samples")
    with TestClient(app2) as client:
        # Restart marks active run interrupted.
        assert client.get("/api/runs/run-partial").json()["run"]["status"] == "interrupted"

        resumed = client.post("/api/runs/run-partial/resume")
        assert resumed.status_code == 202
        for _ in range(50):
            detail = client.get("/api/runs/run-partial").json()
            if detail["run"]["status"] == "completed":
                break
            time.sleep(0.05)

        assert detail["run"]["status"] == "completed"
        assert detail["run"]["completed"] == 5
        by_tid = {r["task_id"]: r for r in detail["rows"]}
        assert len(by_tid) == 5
        # Existing rows were preserved without re-running.
        assert by_tid[tasks[0]["id"]]["prediction"] == "SENTINEL_EXISTING"
        assert by_tid[tasks[1]["id"]]["prediction"] == "SENTINEL_EXISTING"
        assert by_tid[tasks[2]["id"]]["prediction"] == "0"

        # Verify configurable concurrency (concurrency=2) completes cleanly.
        par = client.post("/api/runs", json={"dataset_id": ds["id"], "models": ["offline/baseline"], "limit": 6, "concurrency": 2})
        assert par.status_code == 202
        par_id = par.json()["id"]
        for _ in range(50):
            par_detail = client.get(f"/api/runs/{par_id}").json()
            if par_detail["run"]["status"] == "completed":
                break
            time.sleep(0.05)
        assert par_detail["run"]["status"] == "completed"
        assert par_detail["run"]["concurrency"] == 2
        assert len(par_detail["rows"]) == 6
