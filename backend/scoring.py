"""Deterministic scoring for the four JunctionSight answer formats."""

import json
import re
from collections import Counter, defaultdict
from statistics import fmean


class InvalidAnswer(ValueError):
    """The prediction does not have the required answer shape."""


def _label(value):
    if not isinstance(value, str) or not value.strip():
        raise InvalidAnswer
    return " ".join(value.casefold().split())


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidAnswer
        result[key] = value
    return result


def _invalid_number(_):
    raise InvalidAnswer


def _normalized(value, expected):
    if type(expected) is int:
        if type(value) is not int:
            raise InvalidAnswer
        return value
    if isinstance(expected, str):
        return _label(value)
    if isinstance(expected, list):
        if not isinstance(value, list):
            raise InvalidAnswer
        labels = [_label(item) for item in value]
        if len(set(labels)) != len(labels):
            raise InvalidAnswer
        return frozenset(labels)
    if isinstance(expected, dict):
        if not isinstance(value, dict) or value.keys() != expected.keys():
            raise InvalidAnswer
        return {key: _normalized(value[key], ref) for key, ref in expected.items()}
    raise InvalidAnswer


def parse_answer(prediction, expected):
    """Parse one prediction using only the reference's answer type and field names."""
    if not isinstance(prediction, str) or len(prediction) > 65536:
        raise InvalidAnswer
    text = prediction.strip()
    fence = re.fullmatch(r"```(?:json)?[ \t]*\r?\n(.*?)\r?\n```", text, re.I | re.S)
    if fence:
        text = fence.group(1).strip()
    try:
        value = json.loads(text, object_pairs_hook=_unique_keys, parse_constant=_invalid_number)
    except json.JSONDecodeError:
        if not isinstance(expected, str):
            raise InvalidAnswer from None
        value = text
    except (ValueError, RecursionError):
        raise InvalidAnswer from None
    return _normalized(value, expected)


def score(task, prediction):
    expected = task["expected"]
    try:
        return parse_answer(prediction, expected) == _normalized(expected, expected)
    except InvalidAnswer:
        return False


def _ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def _stats(rows):
    total = len(rows)
    correct = sum(bool(row["correct"]) and not row.get("error") for row in rows)
    errors = sum(bool(row.get("error")) for row in rows)
    latencies = [row["latency_ms"] for row in rows if row.get("latency_ms") is not None]
    return {
        "count": total, "correct": correct, "errors": errors,
        "accuracy": _ratio(correct, total), "error_rate": _ratio(errors, total),
        "avg_latency_ms": fmean(latencies) if latencies else None,
    }


def _breakdown(rows, key):
    groups = defaultdict(list)
    for row in rows:
        groups[row[key]].append(row)
    return {label: _stats(group) for label, group in sorted(groups.items())}


def _comparison(rows):
    tasks = defaultdict(list)
    for row in rows:
        tasks[row["model"]].append(row["task_id"])
    models = sorted(tasks)
    count = 0
    if len(models) < 2:
        reason = "At least two models are required."
    elif len({row.get("run_id") for row in rows}) != 1:
        reason = "Select one run to compare its fixed task sample."
    elif len({row.get("mode") for row in rows}) != 1:
        reason = "Offline demonstrations and live runs are reported separately."
    elif any(len(ids) != len(set(ids)) for ids in tasks.values()):
        reason = "A model has repeated task IDs."
    elif len({frozenset(ids) for ids in tasks.values()}) != 1:
        reason = "Models evaluated different task samples."
    else:
        count = len(tasks[models[0]])
        reason = "Each model attempted the same task IDs in this run."
    return {"comparable": count > 0, "reason": reason, "task_count": count, "models": models}


def summarize(rows):
    """Summarize attempts without silently dropping parse or provider failures."""
    rows = list(rows)
    matrices = defaultdict(lambda: defaultdict(Counter))
    set_counts = defaultdict(Counter)
    for row in rows:
        expected = row["expected"]
        if not isinstance(expected, (str, list)):
            continue
        try:
            if row.get("error"):
                raise InvalidAnswer
            parsed = parse_answer(row.get("prediction"), expected)
        except InvalidAnswer:
            parsed = None
        category = row["category"]
        if isinstance(expected, str):
            # Long explanations cannot be plausible dashboard class labels.
            label = parsed if parsed and len(parsed) <= 60 else "(invalid answer)"
            if row.get("error"):
                label = "(provider error)"
            matrices[category][_label(expected)][label] += 1
        else:
            actual = parsed or frozenset()
            target = _normalized(expected, expected)
            counts = set_counts[category]
            counts.update(tp=len(actual & target), fp=len(actual - target), fn=len(target - actual))

    set_metrics = {}
    for category, counts in set_counts.items():
        tp, fp, fn = (counts[k] for k in ("tp", "fp", "fn"))
        set_metrics[category] = {
            **counts, "precision": _ratio(tp, tp + fp), "recall": _ratio(tp, tp + fn),
            "f1": _ratio(2 * tp, 2 * tp + fp + fn),
        }
    confusion = {
        category: {actual: dict(predictions) for actual, predictions in matrix.items()}
        for category, matrix in matrices.items()
    }
    return {
        **_stats(rows), "by_category": _breakdown(rows, "category"),
        "by_difficulty": _breakdown(rows, "difficulty"), "by_model": _breakdown(rows, "model"),
        "by_mode": _breakdown(rows, "mode"), "confusion": confusion, "sets": set_metrics,
        "comparison": _comparison(rows),
    }
