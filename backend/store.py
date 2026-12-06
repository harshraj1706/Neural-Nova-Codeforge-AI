"""Local benchmark storage. Images and their metadata commit together."""

from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


SCHEMA = """
CREATE TABLE IF NOT EXISTS scenes (
    id TEXT PRIMARY KEY, metadata TEXT NOT NULL, png BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS datasets (id TEXT PRIMARY KEY, doc TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY, scene_id TEXT NOT NULL REFERENCES scenes(id), doc TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS tasks_scene ON tasks(scene_id);
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY, dataset_id TEXT NOT NULL REFERENCES datasets(id), doc TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS results (
    run_id TEXT NOT NULL REFERENCES runs(id),
    task_id TEXT NOT NULL REFERENCES tasks(id), model TEXT NOT NULL, doc TEXT NOT NULL,
    PRIMARY KEY (run_id,task_id,model)
);
"""


class Store:
    def __init__(self, directory):
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / "junction.sqlite3"
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=30)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                yield db
        finally:
            db.close()

    def one(self, table, key):
        columns = {"datasets": "doc", "tasks": "doc", "runs": "doc", "scenes": "metadata"}
        with self.connect() as db:
            row = db.execute(f"SELECT {columns[table]} FROM {table} WHERE id=?", (key,)).fetchone()
        if row is None:
            raise KeyError(key)
        return json.loads(row[0])

    def png(self, scene_id):
        with self.connect() as db:
            row = db.execute("SELECT png FROM scenes WHERE id=?", (scene_id,)).fetchone()
        if row is None:
            raise KeyError(scene_id)
        return row[0]

    def records(self, table):
        if table not in {"datasets", "tasks", "runs", "results"}:
            raise ValueError("Unknown table")
        with self.connect() as db:
            return [json.loads(r[0]) for r in db.execute(f"SELECT doc FROM {table} ORDER BY rowid DESC")]

    def results(self, run_id):
        with self.connect() as db:
            return [json.loads(r[0]) for r in db.execute(
                "SELECT doc FROM results WHERE run_id=? ORDER BY rowid", (run_id,)
            )]

    def tasks_for(self, dataset):
        marks = ",".join("?" for _ in dataset["scene_ids"])
        with self.connect() as db:
            return [json.loads(r[0]) for r in db.execute(
                f"SELECT doc FROM tasks WHERE scene_id IN ({marks}) ORDER BY id", dataset["scene_ids"]
            )]

    def initialize_samples(self, folder):
        """Restore inspectable sample files only into a fresh database."""
        folder = Path(folder)
        manifest = folder / "manifest.json"
        if not manifest.exists():
            return
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM datasets LIMIT 1").fetchone():
                return
            sample = json.loads(manifest.read_text())
            for sid in sample["dataset"]["scene_ids"]:
                meta = (folder / "scenes" / f"{sid}.json").read_text()
                png = (folder / "images" / f"{sid}.png").read_bytes()
                db.execute("INSERT INTO scenes VALUES (?,?,?)", (sid, meta, png))
            ds = sample["dataset"]
            db.execute("INSERT INTO datasets VALUES (?,?)", (ds["id"], json.dumps(ds)))
            for t in json.loads((folder / "tasks.json").read_text()):
                db.execute("INSERT INTO tasks VALUES (?,?,?)", (t["id"],t["scene_id"],json.dumps(t)))
            for run in sample["runs"]:
                db.execute("INSERT INTO runs VALUES (?,?,?)", (run["id"],ds["id"],json.dumps(run)))
                results = json.loads((folder / "runs" / f"{run['id']}.json").read_text())
                for row in results:
                    db.execute("INSERT INTO results VALUES (?,?,?,?)",
                               (run["id"],row["task_id"],row["model"],json.dumps(row)))

    def state(self):
        with self.connect() as db:
            scenes = [{"id":sid, "seed":seed, "layout":layout,
                       "image_url":f"/api/scenes/{sid}/image"} for sid,seed,layout in db.execute(
                "SELECT id,json_extract(metadata,'$.seed'),json_extract(metadata,'$.layout') FROM scenes ORDER BY rowid"
            )]
        datasets = self.records("datasets")
        tasks = self.records("tasks")
        counts = {}
        for task in tasks:
            sid = task["scene_id"]
            task["image_url"] = f"/api/scenes/{sid}/image"
            counts[sid] = counts.get(sid, 0) + 1
        for dataset in datasets:
            dataset["task_count"] = sum(counts.get(sid,0) for sid in dataset["scene_ids"])
        return {"datasets":datasets, "tasks":tasks, "runs":self.records("runs"),
                "rows":self.records("results"), "scenes":scenes,
                "settings":{"dataset_version":"1.0","storage":"SQLite"}}
