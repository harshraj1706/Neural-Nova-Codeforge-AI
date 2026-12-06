import csv
import io
import json
import unittest

from backend.reports import render_report
from backend.scoring import score, summarize


def attempt(expected="red", prediction="RED", **changes):
    row = dict(run_id="run-a", model="provider/model", task_id="scene-1:signal",
               scene_id="scene-1", instruction="Which signal?", expected=expected,
               prediction=prediction, category="signal", difficulty="easy",
               latency_ms=100, error=None, mode="live", timestamp="2026-01-01", tokens=5)
    row.update(changes)
    row["correct"] = score(row, row["prediction"]) and not row["error"]
    return row


class TestScoring(unittest.TestCase):
    def test_choice(self):
        for answer in ('"CAR"', 'Car', '  car  ', '```json\n"car"\n```'):
            self.assertTrue(score({"expected": "car"}, answer))
        for answer in ("probably a car", "car\nother answer", '["car"]'):
            self.assertFalse(score({"expected": "car"}, answer))

    def test_counts_are_exact_and_typed(self):
        self.assertTrue(score({"expected": 3}, '3'))
        for answer in ('3.1', '3.0', '"3"', 'true', '3 cars', None, '03'):
            self.assertFalse(score({"expected": 3}, answer))

    def test_sets_and_objects(self):
        reference = {"expected": ["east", "west"]}
        self.assertTrue(score(reference, '["West","East"]'))
        self.assertFalse(score(reference, '["West","East","East"]'))
        reference = {"expected": {"count": 1, "state": "green"}}
        self.assertTrue(score(reference, '{"state":" GREEN ","count":1}'))
        for answer in ('{"count":1,"state":"green","extra":0}', '{"count":true,"state":"green"}',
                       '{"count":0,"state":"green","count":1}', '{"count":1}'):
            self.assertFalse(score(reference, answer))

    def test_failures_and_confusion(self):
        rows = [attempt(), attempt("green", "red", task_id="t2"), attempt("green", None, task_id="t3",
                error="provider unavailable", latency_ms=400)]
        metrics = summarize(rows)
        self.assertAlmostEqual(metrics["accuracy"], 1/3)
        self.assertEqual(metrics["avg_latency_ms"], 200)
        self.assertEqual(metrics["confusion"]["signal"]["green"], {"red": 1, "(provider error)": 1})
        self.assertAlmostEqual(metrics["by_difficulty"]["easy"]["error_rate"], 1/3)
        self.assertIsNone(summarize([])["accuracy"])

    def test_set_metrics_include_missed_members(self):
        metrics = summarize([attempt(["north", "east"], '["west","north"]'), attempt(["east"], None, error="busy")])
        sets = metrics["sets"]["signal"]
        self.assertEqual((sets["tp"], sets["fp"], sets["fn"]), (1, 1, 2))
        self.assertAlmostEqual(sets["f1"], .4)

    def test_comparisons_require_same_unique_task_ids_and_run(self):
        a, b = attempt(), attempt(model="model-b")
        self.assertTrue(summarize([a, b])["comparison"]["comparable"])
        for changed in ({"run_id":"b"}, {"task_id":"another"}, {"mode":"offline"}):
            self.assertFalse(summarize([a, {**b, **changed}])["comparison"]["comparable"])
        self.assertFalse(summarize([a, a, b])["comparison"]["comparable"])

    def test_reports_preserve_outputs_and_escape_csv(self):
        rows = [attempt(prediction="=FORMULA(), bad"), attempt(expected=["east"], prediction='["east"]')]
        run = {"id":"run-a", "dataset_id":"set-a"}
        export = json.loads(render_report(run, rows, "json"))
        self.assertEqual(export["records"], rows)
        self.assertEqual(export["metrics"]["accuracy"], .5)
        cells = list(csv.DictReader(io.StringIO(render_report(run, rows, "csv"))))
        self.assertEqual(cells[0]["prediction"], "'=FORMULA(), bad")
        self.assertEqual(json.loads(cells[1]["expected"]), ["east"])
        report = render_report(run, rows, "md")
        for text in ("**Miss**", "**Match**", "set-a", "run-a", "50.0%"):
            self.assertIn(text, report)


if __name__ == "__main__":
    unittest.main()
