"""Procedural 768 px orthographic traffic intersections with explicit visible geometry."""
from io import BytesIO
from random import Random

from PIL import Image, ImageDraw

VERSION = "traffic-1.0"
SIZE = 768
CENTER = SIZE // 2
LANE = 38
ARMS = ("north", "east", "south", "west")
HEADINGS = ("south", "west", "north", "east")
SHAPES = {"car": (22, 39), "bus": (26, 57), "truck": (27, 50),
          "motorcycle": (12, 27), "emergency vehicle": (24, 44)}
COLORS = {"car": ["#dc6659", "#72acae", "#899ed7", "#e9cf91", "#bac3cc"],
          "bus": ["#e7b356"], "truck": ["#a5b5ba", "#c8bfae"],
          "motorcycle": ["#d3895a"], "emergency vehicle": ["#e8e9df"]}
SIGNALS = ("red", "amber", "green")


def _turn_box(box, arm, inverse=False):
    x0, y0, x1, y1 = box
    turns = ARMS.index(arm)
    for _ in range((-turns if inverse else turns) % 4):
        x0, y0, x1, y1 = SIZE - 1 - y1, x0, SIZE - 1 - y0, x1
    return [x0, y0, x1, y1]


def _lane_geometry(n, index):
    stop = CENTER - (n * LANE + 4) - 32
    right = CENTER - 3 - (index - 1) * LANE
    return [right - LANE + 2, 1, right, stop - 2]


def _signal_geometry(n):
    x = CENTER - n * LANE - 30
    y = _lane_geometry(n, 1)[3] - 26
    return [x, y, x + 20, y + 49]


def _barrier_geometry(n, index):
    left, _, right, bottom = _lane_geometry(n, index)
    return [left + 2, bottom - 12, right - 2, bottom - 2]


def make_scene(seed: int) -> dict:
    """Generate geometry in display pixels. All queues are ordered front to rear."""
    if type(seed) is not int:
        raise ValueError("The scene seed must be an integer.")
    rng = Random(seed)
    n = rng.choice((1, 2))
    absent = rng.choice(ARMS) if rng.random() < .43 else None
    axis = rng.randrange(2)
    phase = rng.choice(("green", "green", "green", "amber", "red"))
    approaches = {}
    for direction, arm in enumerate(ARMS):
        if arm == absent:
            continue
        state = phase if direction % 2 == axis else "red"
        signal = {"id": f"{arm}-signal", "state": state,
                  "bbox": _turn_box(_signal_geometry(n), arm)}
        lanes = []
        for index in range(1, n + 1):
            name = f"{arm}-{index}"
            bounds = _lane_geometry(n, index)
            center = (bounds[0] + bounds[2]) // 2
            front = bounds[3] - rng.randint(2, 8)
            barrier = None
            if rng.random() < .21:
                barrier = {"id": f"{name}-barrier",
                           "bbox": _turn_box(_barrier_geometry(n, index), arm)}
                front -= 18
            vehicles = []
            for pos in range(rng.randrange(6)):
                kind = rng.choices(tuple(SHAPES), weights=(8, 2, 3, 2, 2))[0]
                width, length = SHAPES[kind]
                left = center - width // 2 + rng.randint(-2, 2)
                if front - length < 3:
                    break
                box = [left, front - length + 1, left + width - 1, front]
                vehicles.append({"id": f"{name}-v{pos+1}", "type": kind,
                                 "heading": HEADINGS[direction], "bbox": _turn_box(box, arm),
                                 "color": rng.choice(COLORS[kind])})
                front = box[1] - rng.randint(8, 15)
            lanes.append({"id": name, "index": index, "bbox": _turn_box(bounds, arm),
                          "vehicles": vehicles, "obstruction": barrier})
        approaches[arm] = {"signal": signal, "lanes": lanes}
    return {"version": VERSION, "id": f"scene-{seed}", "seed": seed,
            "layout": "three-way" if absent else "four-way", "size": [SIZE, SIZE],
            "lanes_per_approach": n, "approaches": approaches}


def _validate(scene):
    arms = scene["approaches"]
    n = scene["lanes_per_approach"]
    if (scene["version"] != VERSION or scene["size"] != [SIZE, SIZE] or
        type(scene["seed"]) is not int or scene["id"] != f"scene-{scene['seed']}" or
        type(n) is not int or n not in (1, 2) or not set(arms) <= set(ARMS) or
        scene["layout"] != {3: "three-way", 4: "four-way"}.get(len(arms))):
        raise ValueError("Invalid scene header, layout, or seed.")
    if len(arms) not in (3, 4):
        raise ValueError("Invalid approach count.")
    active_axes = set()
    for arm, approach in arms.items():
        signal = approach["signal"]
        if (signal["state"] not in SIGNALS or signal["id"] != f"{arm}-signal"
                or signal["bbox"] != _turn_box(_signal_geometry(n), arm)):
            raise ValueError("Invalid signal.")
        if signal["state"] != "red":
            active_axes.add(ARMS.index(arm) % 2)
        if len(approach["lanes"]) != n:
            raise ValueError("Invalid lane count.")
        for idx, lane in enumerate(approach["lanes"], 1):
            bounds = _lane_geometry(n, idx)
            name = f"{arm}-{idx}"
            if (lane["id"] != name or lane["index"] != idx or
                    lane["bbox"] != _turn_box(bounds, arm)):
                raise ValueError("Invalid lane identity or region.")
            front_limit = bounds[3] + 1
            obstacle = lane["obstruction"]
            if obstacle is not None:
                box = _barrier_geometry(n, idx)
                if obstacle["id"] != f"{name}-barrier" or obstacle["bbox"] != _turn_box(box, arm):
                    raise ValueError("Invalid obstruction.")
                front_limit = box[1]
            for i, vehicle in enumerate(lane["vehicles"], 1):
                kind = vehicle["type"]
                box = vehicle["bbox"]
                if len(box) != 4 or any(type(v) is not int for v in box):
                    raise ValueError("Invalid vehicle coordinates.")
                x0, y0, x1, y1 = _turn_box(box, arm, inverse=True)
                if (vehicle["id"] != f"{name}-v{i}" or
                    vehicle["heading"] != HEADINGS[ARMS.index(arm)] or
                    (x1-x0+1, y1-y0+1) != SHAPES[kind] or
                    vehicle["color"] not in COLORS[kind] or
                    not bounds[0] <= x0 <= x1 <= bounds[2] or
                    not bounds[1] <= y0 <= y1 < front_limit):
                    raise ValueError("Invalid, overlapping, or out-of-lane vehicle.")
                front_limit = y0
    if len(active_axes) > 1:
        raise ValueError("Conflicting signal phases.")


def validate_scene(scene):
    """Raise ValueError for incomplete or geometrically inconsistent annotations."""
    try:
        _validate(scene)
    except (KeyError, TypeError, IndexError, AttributeError) as exc:
        raise ValueError("Incomplete scene annotation.") from exc


def _vehicle(kind, color):
    w, h = SHAPES[kind]
    image = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(image)
    outline, glass = "#1f3138", "#264451"
    if kind == "motorcycle":
        for y in (0, h-8):
            d.rounded_rectangle((4, y, 8, y+7), radius=2, fill="#182128")
        d.rounded_rectangle((2, 4, w-3, h-5), radius=4, fill=color, outline=outline)
        d.line((0,h-9,w-1,h-9), fill="#afbbc0",width=2)
        d.ellipse((3, 8,w-3,16), fill="#ced7d6",outline=outline)
        d.point((6,h-4),fill="#fff3c9")
        return image
    d.rounded_rectangle((1, 0, w-2, h-1),radius=4,fill=color,outline=outline,width=1)
    d.line((3,4,3,h-5),fill="#e1e8da")
    if kind == "truck":
        d.rectangle((1,1,w-2,h-16),fill=color,outline=outline)
        for y in range(5,h-16,5):
            d.line((4,y,w-4,y),fill="#75878d")
        d.rectangle((3,h-15,w-4,h-4),fill="#66878f",outline=outline)
        d.rectangle((5,h-11,w-6,h-8),fill=glass)
    elif kind == "bus":
        for y in range(5,h-10,7):
            d.rectangle((3,y,5,y+4),fill=glass)
            d.rectangle((w-6,y,w-4,y+4),fill=glass)
        for y in (13,30):
            d.rounded_rectangle((w//2-3,y,w//2+3,y+5),1,fill="#f6d69a",outline="#9d783d")
        d.rectangle((4,h-9,w-5,h-5),fill=glass)
    else:
        d.polygon([(4,h-13),(w-5,h-13),(w-3,h-8),(3,h-8)],fill=glass)
        d.polygon([(4,7),(w-5,7),(w-6,11),(5,11)],fill=glass)
        if kind == "emergency vehicle":
            d.rectangle((3,14,w//2-1,18),fill="#f0474a")
            d.rectangle((w//2,14,w-4,18),fill="#447bde")
            d.rectangle((w//2-4,23,w//2+3,25),fill="#ce4a47")
            d.rectangle((w//2-2,21,w//2,27),fill="#ce4a47")
    for x in (3,w-6):
        d.line((x,h-3,x+2,h-3),fill="#fff0b8",width=2)
        d.line((x,2,x+2,2),fill="#a94242")
    return image


def _landscape(seed):
    """Plan-view urban blocks. All decorative occlusions stay outside the roadway."""
    rng = Random(f"{VERSION}/land/{seed}")
    canvas = Image.new("RGB", (SIZE, SIZE), "#8c9d85")
    d = ImageDraw.Draw(canvas)
    for i in range(4):
        for j in range(4):
            x, y = i * 192, j * 192
            d.rectangle((x+2,y+2,x+188,y+188), fill=rng.choice(("#a6af94","#a7b49c","#96aa90")))
            for _ in range(90):
                tx, ty = rng.randrange(185), rng.randrange(185)
                d.line((x+tx,y+ty,x+tx+2,y+ty),fill="#98a58b")
            if rng.random() < .7:
                bx, by = x+rng.randint(12,38), y+rng.randint(12,38)
                bw, bh = rng.randint(69,120), rng.randint(65,116)
                d.rectangle((bx-5,by-5,bx+bw+5,by+bh+5), fill="#bfc3b2")
                d.rectangle((bx+5,by+7,bx+bw+4,by+bh+6),fill="#879187")
                d.rectangle((bx,by,bx+bw,by+bh), fill="#c3c6ba",outline="#838b85",width=2)
                d.rectangle((bx+5,by+5,bx+bw-5,by+bh-5), fill="#b3b9ad",outline="#d6d7c9")
                for vent in range(2):
                    tx, ty = bx+11+vent*20, by+12
                    d.rectangle((tx+1,ty+2,tx+15,ty+15),fill="#8f998d")
                    d.rectangle((tx,ty,tx+14,ty+13),fill="#c5cbbd",outline="#8a958c")
                    d.ellipse((tx+3,ty+2,tx+11,ty+10),fill="#9fa89d",outline="#879586")
            for _ in range(rng.randint(3,9)):
                tx, ty = x+rng.randrange(20,172), y+rng.choice((rng.randrange(9,28),rng.randrange(150,183)))
                r = rng.randrange(7,17)
                d.ellipse((tx-r+3,ty-r+4,tx+r+3,ty+r+4), fill="#82927e")
                d.ellipse((tx-r,ty-r,tx+r,ty+r),fill="#6f8875")
                d.ellipse((tx-r,ty-r,tx+r-4,ty+r-5),fill=rng.choice(("#819981","#889b7e","#82977a")))
    return canvas


def _turn_image(image, arm):
    rotation = {"east": Image.Transpose.ROTATE_270, "south": Image.Transpose.ROTATE_180,
                "west": Image.Transpose.ROTATE_90}
    return image if arm == "north" else image.transpose(rotation[arm])


def render_scene(scene: dict) -> bytes:
    """Return a PNG without text chunks or annotations embedded in the file."""
    validate_scene(scene)
    canvas = _landscape(scene["seed"])
    d = ImageDraw.Draw(canvas)
    n = scene["lanes_per_approach"]
    half = n*LANE + 4
    arms = scene["approaches"]
    # Two passes form a single uninterrupted junction through the center.
    for extra, color in ((21,"#808d82"), (19,"#cbcdbe"), (3,"#e0dfcd"), (0,"#4b555c")):
        edge = half + extra
        d.rectangle((CENTER-edge,CENTER-edge,CENTER+edge-1,CENTER+edge-1),fill=color)
        for arm in arms:
            d.rectangle(_turn_box([CENTER-edge,0,CENTER+edge-1,CENTER],arm),fill=color)
    for arm, approach in arms.items():
        surface = Image.new("RGBA", (SIZE,SIZE))
        s = ImageDraw.Draw(surface)
        stop = _lane_geometry(n,1)[3]+2
        edge_y = CENTER-half
        for x in (CENTER-half+2,CENTER+half-4):
            s.line((x,0,x,stop-1),fill="#a4ada8",width=2)
        for x in (CENTER-3,CENTER+2):
            s.line((x,0,x,stop),fill="#e3bd66",width=2)
        for i in range(1,n):
            for x in (CENTER-LANE*i-2,CENTER+LANE*i+1):
                for pos in range(0,stop,29):
                    s.rectangle((x,pos,x+1,min(pos+14,stop)),fill="#d8dbcf")
        s.rectangle((CENTER-half+5,stop,CENTER-6,stop+3),fill="#f1efde")
        for x in range(CENTER-half+7,CENTER+half-6,11):
            s.rectangle((x,edge_y-20,x+5,edge_y-5),fill="#dfdfcf")
        for pos in range(12,stop,24):
            for x in (CENTER-half-15,CENTER+half+4):
                s.line((x,pos,x+10,pos),fill="#b9beaf")
        # Signal head and post.
        x,y,x1,y1 = _signal_geometry(n)
        s.rectangle((x+8,y1-1,x+12,y1+6),fill="#788174")
        s.rounded_rectangle((x,y,x1,y1),radius=5,fill="#18272c",outline="#b6bba9",width=1)
        for j,(state,color) in enumerate(zip(SIGNALS,("#fa6559","#ffcb59","#55e399"))):
            cy = y+9+15*j
            s.ellipse((x+4,cy-6,x+16,cy+6), fill=color if approach["signal"]["state"] == state else "#384446")
            if approach["signal"]["state"] == state:
                s.ellipse((x+6,cy-4,x+9,cy-1), fill="#fff2d3")
        for lane in approach["lanes"]:
            if lane["obstruction"]:
                x,y,x1,y1 = _barrier_geometry(n,lane["index"])
                s.rectangle((x+1,y,x1-1,y1),fill="#232e32")
                s.rectangle((x,y+2,x1,y1-2),fill="#f2dbc2")
                for p in range(x+3,x1-3,9):
                    s.polygon([(p,y+2),(p+5,y+2),(p+1,y1-2),(p-3,y1-2)],fill="#e78044")
            for vehicle in lane["vehicles"]:
                x,y,_,_ = _turn_box(vehicle["bbox"],arm,inverse=True)
                sprite = _vehicle(vehicle["type"],vehicle["color"])
                surface.alpha_composite(sprite,(x,y))
        surface = _turn_image(surface,arm)
        canvas.paste(surface,(0,0),surface)
    output = BytesIO()
    canvas.save(output,format="PNG",compress_level=6)
    return output.getvalue()
