"""Generate judge-only references and validate them against the delivered image."""

import json
import random
from hashlib import sha256
from collections import Counter
from io import BytesIO

from PIL import Image, ImageChops, ImageColor

from .scenes import render_scene, validate_scene


DIRECTIONS = ("north", "east", "south", "west")
TYPES = ("car", "bus", "truck", "motorcycle", "emergency vehicle")
STATES = ("red", "amber", "green")
MAP_KEY = "North is the top of the image. An approach is named for the side it comes from. "
TYPE_KEY = (
    "Use these vehicle classes: car (sedan), bus (long passenger vehicle), "
    "truck (box and cab), motorcycle (narrow body and rider), or emergency vehicle "
    "(roof lightbar). "
)


def _lane_name(approach, lane, count):
    if count == 1:
        return f"the inbound lane on the {approach} approach"
    side = "nearest the yellow centerline" if lane["index"] == 1 else "nearest the sidewalk"
    return f"the inbound lane {side} on the {approach} approach"


def _ref(obj, kind):
    return {"id": obj["id"], "kind": kind, "bbox": list(obj["bbox"])}


def _lane_refs(lanes):
    refs = []
    for lane in lanes:
        refs.append(_ref(lane, "lane"))
        if lane["obstruction"] is not None:
            refs.append(_ref(lane["obstruction"], "obstruction"))
        refs.extend(_ref(v, "vehicle") for v in lane["vehicles"])
    return refs


def _tasks_from_metadata(scene):
    """Derive from geometric objects, never from image captions or model text."""
    seed = scene["seed"]
    rng = random.Random(f"junctionsight/tasks/v1/{seed}")
    approaches = scene["approaches"]
    arms = [a for a in DIRECTIONS if a in approaches]
    lanes = [(a, lane) for a in arms for lane in approaches[a]["lanes"]]
    all_lanes = [lane for _, lane in lanes]
    occupied = [(a, lane) for a, lane in lanes if lane["vehicles"]]
    lane_count = scene["lanes_per_approach"]
    image_ref = f"/api/scenes/{scene['id']}/image"
    tasks = []

    def add(category, difficulty, question, answer, fmt, evidence, rule, options=()):
        criteria = {"match": "exact", "numeric_tolerance": 0}
        if options:
            criteria["options"] = list(options)
        if fmt == "choice":
            response = "Reply with one JSON string chosen from " + ", ".join(map(json.dumps, options)) + "."
        elif fmt == "integer":
            response = "Reply with one nonnegative JSON integer."
        elif fmt == "set":
            response = "Reply with a JSON array of unique approach names (north, east, south, west), or [] for none."
            criteria["order"] = "ignored"
        else:
            response = 'Reply with a JSON object using exactly the keys "vehicles" (integer) and "barrier" ("present" or "absent").'
        tasks.append({
            "id": f"{scene['id']}:{category}", "scene_id": scene["id"], "seed": seed,
            "image_ref": image_ref, "image": image_ref,
            "instruction": MAP_KEY + question + " " + response,
            "expected": answer, "category": category, "difficulty": difficulty,
            "criteria": criteria, "format": fmt, "evidence": evidence,
            "derivation": {"source": "scene geometry", "version": "1", "rule": rule},
        })

    a, lane = rng.choice(lanes)
    location = _lane_name(a, lane, lane_count)
    add("counting", "easy", f"How many vehicles are in {location}?",
        len(lane["vehicles"]), "integer", _lane_refs([lane]), "Count all vehicle bodies in the indicated lane.")

    if occupied:
        a, lane = rng.choice(occupied)
        location = _lane_name(a, lane, lane_count)
        front = lane["vehicles"][0]
        add("identification", "easy", TYPE_KEY + f"What type of vehicle is closest to the stop line in {location}?",
            front["type"], "choice", _lane_refs([lane]), "Read the type of the first object in stop-line order.", TYPES)

    first, second = rng.sample(arms, 2)
    counts = [sum(len(lane["vehicles"]) for lane in approaches[a]["lanes"]) for a in (first, second)]
    winner = "tie" if counts[0] == counts[1] else (first if counts[0] > counts[1] else second)
    add("queue_comparison", "medium",
        f"Compare the {first} and {second} approaches. Which has more queued vehicles, counting every inbound lane? All vehicles shown are queued.",
        winner, "choice", _lane_refs(approaches[first]["lanes"] + approaches[second]["lanes"]),
        "Compare the sums of lane vehicle counts for both specified approaches, retaining ties.", (first, second, "tie"))

    spatial = []
    for a, lane in occupied:
        vehicles = lane["vehicles"]
        unique_types = [v for v in vehicles if sum(o["type"] == v["type"] for o in vehicles) == 1]
        if len(unique_types) >= 2:
            spatial.append((a, lane, unique_types))
    if spatial:
        a, lane, unique = rng.choice(spatial)
        left, right = rng.sample(unique, 2)
        options = (left["type"], right["type"])
        nearer = min((left, right), key=lane["vehicles"].index)
        location = _lane_name(a, lane, lane_count)
        add("spatial_relation", "medium", TYPE_KEY + f"In {location}, which is nearer to the intersection center, the {options[0]} or the {options[1]}?",
            nearer["type"], "choice", _lane_refs([lane]),
            "Find the two uniquely typed vehicles in this lane and compare their stop-line order.", options)

    a, lane = rng.choice(lanes)
    location = _lane_name(a, lane, lane_count)
    add("lane_occupancy", "medium",
        f"Inspect {location}. Report its vehicle count and whether an orange-and-white lane barrier is present.",
        {"vehicles": len(lane["vehicles"]), "barrier": "present" if lane["obstruction"] else "absent"},
        "object", _lane_refs([lane]), "Count the lane vehicles and test the lane obstruction field.")

    blocked = [a for a in arms if any(lane["obstruction"] for lane in approaches[a]["lanes"])]
    add("obstruction", "hard", "Which approaches have an orange-and-white barrier across at least one inbound lane? Inspect the entire intersection.",
        blocked, "set", _lane_refs(all_lanes),
        "Collect the distinct approach names with at least one obstructed lane.", DIRECTIONS)

    a = rng.choice(arms)
    signal = approaches[a]["signal"]
    add("signal_state", "easy", f"Which light is illuminated on the signal controlling inbound traffic on the {a} approach?",
        signal["state"], "choice", [_ref(signal, "signal")], "Read the active lens of the specified approach signal.", STATES)

    # A unique class in the whole frame names the target without giving its
    # location. This avoids the shortcut of reading a heading from an arm name.
    vehicles = [v for lane in all_lanes for v in lane["vehicles"]]
    unique = [v for v in vehicles if sum(o["type"] == v["type"] for o in vehicles) == 1]
    if unique:
        target = rng.choice(unique)
        add("orientation", "medium", TYPE_KEY + f"In which compass direction is the only {target['type']} facing?",
            target["heading"], "choice", [_ref(v, "vehicle") for v in vehicles],
            "Verify class uniqueness over the entire scene and read the selected vehicle heading.", DIRECTIONS)

    a = rng.choice(arms)
    signal = approaches[a]["signal"]
    approach_lanes = approaches[a]["lanes"]
    admissible = sum(bool(lane["vehicles"]) and lane["obstruction"] is None for lane in approach_lanes)
    add("route_clearance", "hard",
        f"On the {a} approach, how many vehicles may enter in the next simulation step? In this benchmark exactly one front vehicle per occupied lane may enter if its signal is green and its lane has no orange-and-white barrier. Red and amber hold all vehicles. Ignore other approaches.",
        admissible if signal["state"] == "green" else 0, "integer",
        [_ref(signal, "signal")] + _lane_refs(approach_lanes),
        "For a green approach sum occupied, unobstructed inbound lanes. Otherwise return zero.")
    return tasks


def _crop(pixels, bbox):
    x0, y0, x1, y1 = bbox
    return pixels.crop((x0, y0, x1 + 1, y1 + 1))


def _colors(image):
    return Counter({color: count for count, color in image.getcolors(image.width * image.height)})


def _validate_visible_semantics(scene, pixels):
    """Read color witnesses from the rendered pixels independently of render_scene."""
    lenses = {"red": (250, 101, 89), "amber": (255, 203, 89), "green": (85, 227, 153)}
    headlamps = {"motorcycle": (255, 243, 201), "paired": (255, 240, 184)}
    stripe = (231, 128, 68)
    for arm in scene["approaches"].values():
        signal = arm["signal"]
        colors = _colors(_crop(pixels, signal["bbox"]))
        illuminated = [state for state, color in lenses.items() if colors[color] >= 20]
        if illuminated != [signal["state"]]:
            raise ValueError("Rendered signal lens disagrees with its state")
        for lane in arm["lanes"]:
            lane_colors = _colors(_crop(pixels, lane["bbox"]))
            obstacle = lane["obstruction"]
            barrier_area = _colors(_crop(pixels, obstacle["bbox"]))[stripe] if obstacle else 0
            if (obstacle and barrier_area < 10) or lane_colors[stripe] != barrier_area:
                raise ValueError("Barrier stripe evidence disagrees with the lane annotation")
            marked = Counter()
            for vehicle in lane["vehicles"]:
                sprite = _crop(pixels, vehicle["bbox"])
                colors = _colors(sprite)
                light = headlamps["motorcycle" if vehicle["type"] == "motorcycle" else "paired"]
                if colors[ImageColor.getrgb(vehicle["color"])] < 3 or not colors[light]:
                    raise ValueError("Vehicle lacks visible body or headlamp evidence")
                # Only the front half should contain headlights. This also
                # catches a sprite rotated backwards relative to its metadata.
                w, h = sprite.size
                front = {"north": (0, 0, w, h // 2), "south": (0, h // 2, w, h),
                         "east": (w // 2, 0, w, h), "west": (0, 0, w // 2, h)}
                if _colors(sprite.crop(front[vehicle["heading"]]))[light] != colors[light]:
                    raise ValueError("Vehicle headlights contradict its reported heading")
                marked[light] += colors[light]
            if any(lane_colors[color] != marked[color] for color in headlamps.values()):
                raise ValueError("Lane contains unaccounted vehicle headlamp evidence")


def _inspect_image(scene, png):
    validate_scene(scene)
    # Compare decoded pixels so a different lossless PNG serialization is valid.
    with Image.open(BytesIO(png)) as source:
        if source.format != "PNG" or list(source.size) != list(scene["size"]):
            raise ValueError("Image format or dimensions differ from the scene specification")
        source.load()
        if source.n_frames != 1 or source.info or source.mode != "RGB":
            raise ValueError("Expected a single opaque RGB frame without embedded metadata")
        pixels = source.copy()
    with Image.open(BytesIO(render_scene(scene))) as canonical:
        if ImageChops.difference(pixels, canonical.convert("RGB")).getbbox():
            raise ValueError("Image pixels differ from the declared scene")
    _validate_visible_semantics(scene, pixels)
    return pixels


def make_tasks(scene, png: bytes):
    """Produce validated private packages. Only PNG and instruction enter inference."""
    pixels = _inspect_image(scene, png)
    tasks = _tasks_from_metadata(scene)
    digest = sha256(png).hexdigest()
    checked = set()
    for task in tasks:
        for ref in task["evidence"]:
            if ref["id"] in checked:
                continue
            x0, y0, x1, y1 = ref["bbox"]
            if not (0 <= x0 < x1 < pixels.width and 0 <= y0 < y1 < pixels.height):
                raise ValueError("Evidence box outside image")
            if ref["kind"] != "lane":
                extrema = pixels.crop((x0, y0, x1 + 1, y1 + 1)).getextrema()
                if max(high - low for low, high in extrema) < 24:
                    raise ValueError("Object has insufficient visible contrast")
            checked.add(ref["id"])
        task["ground_truth"] = {"scene_id": scene["id"], "image_sha256": digest, "source": "procedural scene"}
    return tasks


def validate_task(task, scene, png: bytes):
    """Recheck a saved package and reject mutated wording, region or answer data."""
    canonical = {item["id"]: item for item in make_tasks(scene, png)}
    reference = canonical.get(task.get("id"))
    if reference is None or json.dumps(task, sort_keys=True) != json.dumps(reference, sort_keys=True):
        raise ValueError("Task differs from its validated visual evidence or specification")
