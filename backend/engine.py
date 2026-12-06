"""Generate and evaluate versioned datasets without exposing the answer key."""

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
import random
import threading
from time import monotonic
from uuid import uuid4

from . import adapters
from .providers import ProviderUnavailable
from .scenes import make_scene, render_scene
from .tasks import make_tasks
from .scoring import score
from .store import now


def default_concurrency() -> int:
    raw = os.environ.get("JUNCTION_EVAL_CONCURRENCY", "1").strip()
    if raw.isdigit():
        return max(1, min(4, int(raw)))
    return 1


def create_dataset(store, seed, count):
    dataset_id = f"junction-v1-{seed}-{count}"
    try:
        return store.one("datasets", dataset_id)
    except KeyError:
        pass
    scenes = [make_scene(i) for i in range(seed, seed + count)]
    encoded = [(s["id"], json.dumps(s), render_scene(s)) for s in scenes]
    dataset = {"id": dataset_id, "version": "1.0", "seed": seed, "count": count,
               "scene_ids": [s["id"] for s in scenes], "created_at": now()}
    with store.connect() as db:
        db.executemany("INSERT OR IGNORE INTO scenes VALUES (?,?,?)", encoded)
        db.execute("INSERT OR IGNORE INTO datasets VALUES (?,?)", (dataset_id, json.dumps(dataset)))
    return store.one("datasets", dataset_id)


def create_tasks(store, dataset_id):
    dataset = store.one("datasets", dataset_id)
    tasks = []
    for sid in dataset["scene_ids"]:
        tasks.extend(make_tasks(store.one("scenes", sid), store.png(sid)))
    with store.connect() as db:
        db.executemany("INSERT OR IGNORE INTO tasks VALUES (?,?,?)",
                       ((t["id"], t["scene_id"], json.dumps(t)) for t in tasks))
    return {"dataset_id": dataset_id, "task_count": len(tasks)}


def select_tasks(tasks, seed, limit):
    groups = defaultdict(list)
    rng = random.Random(seed)
    shuffled = sorted(tasks, key=lambda t: t["id"])
    rng.shuffle(shuffled)
    for task in shuffled:
        groups[task["category"]].append(task)
    selected = []
    while len(selected) < limit and any(groups.values()):
        for category in sorted(groups):
            if groups[category] and len(selected) < limit:
                selected.append(groups[category].pop())
    return selected


def prepare_run(store, dataset_id, models, limit, concurrency: int | None = None):
    dataset = store.one("datasets", dataset_id)
    chosen = select_tasks(store.tasks_for(dataset), dataset["seed"], limit)
    if not chosen:
        raise ValueError("Generate tasks for this dataset before evaluating it.")
    ids = [task["id"] for task in chosen]
    modes = {"offline" if m.startswith("offline/") else "live" for m in models}
    workers = default_concurrency() if concurrency is None else max(1, min(4, int(concurrency)))
    run = {"id": "run-" + uuid4().hex[:12], "dataset_id": dataset_id, "models": models,
           "mode": next(iter(modes)) if len(modes) == 1 else "mixed", "task_ids": ids,
           "task_set": hashlib.sha256(json.dumps(ids).encode()).hexdigest(),
           "dataset_version": dataset["version"], "dataset_seed": dataset["seed"],
           "created_at": now(), "status": "queued", "completed": 0,
           "total": len(ids) * len(models), "concurrency": workers}
    with store.connect() as db:
        db.execute("INSERT INTO runs VALUES (?,?,?)", (run["id"], dataset_id, json.dumps(run)))
    return run


def prepare_resume(store, run_id: str, concurrency: int | None = None):
    run = store.one("runs", run_id)
    if run["status"] not in ("interrupted", "failed"):
        raise ValueError("Only interrupted or failed runs can be resumed.")
    existing = store.results(run_id)
    run["completed"] = len(existing)
    run["status"] = "queued"
    run.pop("finished_at", None)
    if concurrency is not None:
        run["concurrency"] = max(1, min(4, int(concurrency)))
    else:
        run.setdefault("concurrency", default_concurrency())
    with store.connect() as db:
        _save_run(db, run)
    return run


def _save_run(db, run):
    db.execute("UPDATE runs SET doc=? WHERE id=?", (json.dumps(run), run["id"]))


def _evaluate_one(task, png, model, run_id):
    start = monotonic()
    prediction = error = tokens = None
    correct = False
    try:
        prediction, tokens = adapters.infer(model, png, task["instruction"])
        correct = score(task, prediction)
    except ProviderUnavailable as exc:
        error = str(exc)
    except Exception:
        error = "Provider response could not be evaluated."
    row = {k: task[k] for k in ("scene_id", "instruction", "expected", "category", "difficulty", "format")}
    row.update({
        "model": model, "task_id": task["id"], "prediction": prediction, "correct": correct,
        "latency_ms": round((monotonic() - start) * 1000, 2), "tokens": tokens, "error": error,
        "timestamp": now(), "run_id": run_id, "mode": "offline" if model.startswith("offline/") else "live",
    })
    return row


def execute_run(store, run_id):
    run = store.one("runs", run_id)
    existing = {(r["task_id"], r["model"]) for r in store.results(run_id)}
    run["completed"] = len(existing)
    run["status"] = "running"
    db_lock = threading.Lock()
    try:
        with store.connect() as db:
            _save_run(db, run)
        pending = []
        for task_id in run["task_ids"]:
            task = store.one("tasks", task_id)
            png = store.png(task["scene_id"])
            for model in run["models"]:
                if (task_id, model) not in existing:
                    pending.append((task, png, model))

        workers = max(1, min(4, int(run.get("concurrency") or default_concurrency())))

        def record_row(row):
            with db_lock:
                with store.connect() as db:
                    cur = db.execute(
                        "INSERT OR IGNORE INTO results VALUES (?,?,?,?)",
                        (run_id, row["task_id"], row["model"], json.dumps(row)),
                    )
                    if cur.rowcount:
                        run["completed"] += 1
                    _save_run(db, run)

        if workers == 1:
            for task, png, model in pending:
                record_row(_evaluate_one(task, png, model, run_id))
        else:
            with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="eval") as pool:
                futures = [pool.submit(_evaluate_one, task, png, model, run_id) for task, png, model in pending]
                for fut in as_completed(futures):
                    record_row(fut.result())

        run["status"] = "completed"
    except Exception:
        run["status"] = "failed"
        raise
    finally:
        run["finished_at"] = now()
        with store.connect() as db:
            _save_run(db, run)
