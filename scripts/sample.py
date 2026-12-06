"""Generate the portable submission dataset and run the chosen evaluation."""
import argparse
import json
from pathlib import Path

from backend import adapters
from backend.engine import create_dataset, create_tasks, prepare_run, execute_run
from backend.reports import render_report
from backend.store import Store


def save(path, doc):
    path.write_text(json.dumps(doc,indent=2,ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--db",required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--live",action="store_true",help="Probe providers and evaluate available live models")
    parser.add_argument("--limit",type=int,default=24)
    args = parser.parse_args()
    store = Store(args.db)
    dataset = create_dataset(store,1706,30)
    create_tasks(store,dataset["id"])
    output = args.output
    for folder in ["images","scenes","runs"]:
        (output / folder).mkdir(parents=True,exist_ok=True)
    tasks = store.tasks_for(dataset)
    save(output/"tasks.json",tasks)
    for sid in dataset["scene_ids"]:
        save(output/"scenes"/f"{sid}.json",store.one("scenes",sid))
        (output/"images"/f"{sid}.png").write_bytes(store.png(sid))
    model_groups = [[adapters.OFFLINE]]
    if args.live:
        live = [m["model"] for m in adapters.discover() if m["available"] and m["provider"] != "offline"]
        if live:
            model_groups.append(live)
    completed = []
    for models in model_groups:
        run = prepare_run(store,dataset["id"],models,args.limit)
        execute_run(store,run["id"])
        run = store.one("runs",run["id"])
        rows = store.results(run["id"])
        save(output/"runs"/f"{run['id']}.json",rows)
        for fmt in ("md","csv"):
            (output/"runs"/f"{run['id']}.{fmt}").write_text(render_report(run,rows,fmt))
        completed.append(run)
        save(output/"manifest.json",{"dataset":dataset,"runs":completed})
        print(f"{dataset['count']} scenes, {len(tasks)} validated tasks, {len(rows)} recorded attempts.")
        for model in models:
            selected = [r for r in rows if r["model"]==model]
            print(model, sum(r["correct"] for r in selected), "correct;",sum(bool(r["error"]) for r in selected),"errors")


if __name__ == "__main__":
    main()
