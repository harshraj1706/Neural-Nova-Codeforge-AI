"""Exports for a stored evaluation run."""

import csv
import html
import io
import json

from .scoring import summarize


COLUMNS = (
    "run_id", "model", "mode", "task_id", "scene_id", "category", "difficulty",
    "instruction", "prediction", "expected", "correct", "latency_ms", "tokens",
    "error", "timestamp",
)


def _raw(value):
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _csv(rows):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(COLUMNS)
    for row in rows:
        cells = [_raw(row.get(column)) for column in COLUMNS]
        # A quoted CSV field can still be executed as a spreadsheet formula.
        writer.writerow(["'" + cell if cell.lstrip().startswith(("=", "+", "-", "@")) else cell for cell in cells])
    return output.getvalue()


def _md(value):
    text = html.escape(" ".join(_raw(value).split()))
    for char in "\\|`*_[~":
        text = text.replace(char, "\\" + char)
    return text


def _pct(value):
    return "—" if value is None else f"{value:.1%}"


def _markdown(run, rows, metrics):
    lines = [
        "# JunctionSight AI evaluation report", "",
        f"Run **{_md(run.get('id', run.get('run_id', '')))}** • {_md(run.get('status', ''))}", "",
        "## Dataset and methodology", "",
        f"Dataset **{_md(run.get('dataset_id', 'see task IDs below'))}**. "
        f"The selected records span {len({r['scene_id'] for r in rows})} synthetic scenes "
        f"and {len({r['task_id'] for r in rows})} distinct visual tasks.",
        "",
        "Each live prediction uses the rendered image and task instruction. A deterministic "
        "scene rule establishes the reference. Accuracy counts exact matches over all attempts, "
        "including transport failures. Offline rows come from a simulated baseline.", "",
        f"Dataset version **{_md(run.get('dataset_version', 'unspecified'))}**, "
        f"seed **{_md(run.get('dataset_seed', 'unspecified'))}**. "
        f"Stored attempts **{len(rows)}** of **{_md(run.get('total', len(rows)))}** planned.", "",
        "## Models and results", "",
        "| Model | Mode | Correct / attempted | Accuracy | Mean latency | Provider errors |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for model, stats in metrics["by_model"].items():
        modes = sorted({r["mode"] for r in rows if r["model"] == model})
        latency = stats["avg_latency_ms"]
        time = "—" if latency is None else f"{latency:.0f} ms"
        lines.append(f"| {_md(model)} | {_md(', '.join(modes))} | {stats['correct']} / {stats['count']} "
                     f"| {_pct(stats['accuracy'])} | {time} | {stats['errors']} |")
    comparison = metrics["comparison"]["reason"]
    if run.get("status") in {"queued", "running", "failed", "interrupted"}:
        comparison = "This run is incomplete. The table describes recorded attempts to date."
    lines.extend(["", comparison, "", "## Category findings", ""])
    for model in metrics["by_model"]:
        sample = [r for r in rows if r["model"] == model]
        categories = summarize(sample)["by_category"]
        lines.extend([f"### {_md(model)}", "", "| Category | Matches | Accuracy |", "|---|---:|---:|"])
        for label, entry in sorted(categories.items()):
            lines.append(f"| {_md(label)} | {entry['correct']}/{entry['count']} | {_pct(entry['accuracy'])} |")
        ordered = sorted(categories, key=lambda category: categories[category]["accuracy"])
        if ordered:
            low, high = categories[ordered[0]]["accuracy"], categories[ordered[-1]]["accuracy"]
            if low == high:
                lines.extend(["", f"All observed categories scored {_pct(low)} in this sample."])
            else:
                for label, value in (("Highest", high), ("Lowest", low)):
                    names = ", ".join(_md(k) for k in ordered if categories[k]["accuracy"] == value)
                    lines.extend(["", f"{label} observed category accuracy was {_pct(value)} ({names})."])
        lines.append("")
    lines.extend(["## Example predictions", ""])
    for model in metrics["by_model"]:
        for correct in (True, False):
            group = [r for r in rows if r["model"] == model and bool(r["correct"]) == correct]
            for row in group[:2]:
                lines.extend([
                    f"- **{'Match' if correct else 'Miss'}** · {_md(model)} · {_md(row['task_id'])}. "
                    f"{_md(row['instruction'])} Reference: {_md(row['expected'])}. "
                    f"Response: {_md(row.get('error') or row.get('prediction'))}.",
                ])
    lines.extend([
        "", "## Limitations", "",
        "Counts describe only the listed tasks. Several questions can use the same scene, so "
        "their outcomes are correlated. An error or an unparseable answer counts as a miss. "
        "Latency includes local request and proxy time. Token counts depend on provider reporting. "
        "Synthetic, top-down results do not certify a model for real traffic operations.", "",
    ])
    return "\n".join(lines)


def render_report(run, rows, fmt):
    """Export stored attempts. CSV preserves nested answers as JSON text."""
    rows = list(rows)
    if fmt == "csv":
        return _csv(rows)
    metrics = summarize(rows)
    if fmt == "json":
        return json.dumps({"run": run, "metrics": metrics, "records": rows}, indent=2, ensure_ascii=False)
    if fmt == "md":
        return _markdown(run, rows, metrics)
    raise ValueError("Choose csv, json, or md.")
