"""Mutation tests for image evidence, answerability and hidden references."""
from copy import deepcopy
from io import BytesIO

import pytest
from PIL import Image, PngImagePlugin

from backend.scenes import make_scene, render_scene
from backend.tasks import make_tasks, validate_task


@pytest.fixture(scope="module")
def example():
    scene = make_scene(42)
    png = render_scene(scene)
    return scene, png, make_tasks(scene, png)


def test_task_categories_and_unique_ids():
    categories = set()
    ids = []
    for seed in range(5):
        scene = make_scene(seed)
        tasks = make_tasks(scene, render_scene(scene))
        categories.update(task["category"] for task in tasks)
        ids.extend(task["id"] for task in tasks)
        assert all(task["seed"] == seed and task["evidence"] for task in tasks)
    assert len(set(ids)) == len(ids)
    assert categories == {"counting", "identification", "queue_comparison", "spatial_relation",
                          "lane_occupancy", "obstruction", "signal_state", "orientation", "route_clearance"}


def test_independent_count_and_multistep_reference(example):
    scene, png, tasks = example
    by_category = {t["category"]: t for t in tasks}
    assert make_tasks(scene, png) == tasks
    counting = by_category["counting"]
    assert counting["expected"] == sum(e["kind"] == "vehicle" for e in counting["evidence"])
    route = by_category["route_clearance"]
    arm_name = next(a for a in scene["approaches"] if f"On the {a} approach" in route["instruction"])
    arm = scene["approaches"][arm_name]
    can_move = [lane for lane in arm["lanes"] if lane["vehicles"] and not lane["obstruction"]]
    assert route["expected"] == (len(can_move) if arm["signal"]["state"] == "green" else 0)
    validate_task(route, scene, png)


@pytest.mark.parametrize("mutation", ["answer", "format", "evidence", "wording", "missing"])
def test_reject_corrupted_reference(example, mutation):
    scene, png, tasks = example
    task = deepcopy(next(t for t in tasks if t["category"] == "counting"))
    if mutation == "answer":
        task["expected"] += 1
    elif mutation == "format":
        task["expected"] = str(task["expected"])
    elif mutation == "evidence":
        task["evidence"][0]["bbox"][0] += 1
    elif mutation == "wording":
        task["instruction"] = "How busy is the junction?"
    else:
        del task["derivation"]
    with pytest.raises(ValueError):
        validate_task(task, scene, png)


def test_reject_erased_signal(example):
    scene, png, _ = example
    with Image.open(BytesIO(png)) as source:
        altered = source.copy()
    signal = next(iter(scene["approaches"].values()))["signal"]
    altered.paste("black", tuple(signal["bbox"]))
    stream = BytesIO()
    altered.save(stream, "PNG")
    with pytest.raises(ValueError, match="pixels"):
        make_tasks(scene, stream.getvalue())


def test_reject_hidden_text(example):
    scene, png, _ = example
    private = PngImagePlugin.PngInfo()
    private.add_text("answers", "hidden reference")
    stream = BytesIO()
    with Image.open(BytesIO(png)) as source:
        source.save(stream, "PNG", pnginfo=private)
    with pytest.raises(ValueError, match="metadata"):
        make_tasks(scene, stream.getvalue())


def test_reject_transparent_frame(example):
    scene, png, _ = example
    stream = BytesIO()
    with Image.open(BytesIO(png)) as source:
        source.putalpha(0)
        source.save(stream, "PNG")
    with pytest.raises(ValueError, match="opaque"):
        make_tasks(scene, stream.getvalue())


def test_no_identification_or_orientation_without_vehicles():
    scene = make_scene(123)
    for arm in scene["approaches"].values():
        for lane in arm["lanes"]:
            lane["vehicles"] = []
            lane["obstruction"] = None
    tasks = {t["category"]: t for t in make_tasks(scene, render_scene(scene))}
    assert {"identification", "orientation", "spatial_relation"}.isdisjoint(tasks)
    assert tasks["queue_comparison"]["expected"] == "tie"
    assert tasks["counting"]["expected"] == tasks["route_clearance"]["expected"] == 0
    assert tasks["obstruction"]["expected"] == []
