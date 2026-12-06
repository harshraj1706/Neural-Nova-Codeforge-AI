"""Invariants on generated geometry and the actual evidence pixels."""
import copy
from io import BytesIO
import json
import unittest

from PIL import Image
from backend.scenes import ARMS, COLORS, SHAPES, SIGNALS, make_scene, render_scene, validate_scene


class SceneTests(unittest.TestCase):
    def test_seed_round_trip_is_pixel_identical(self):
        scene = make_scene(19)
        self.assertEqual(scene, make_scene(19))
        png = render_scene(scene)
        self.assertEqual(png, render_scene(json.loads(json.dumps(scene))))
        self.assertNotEqual(png, render_scene(make_scene(20)))
        with Image.open(BytesIO(png)) as image:
            self.assertEqual(image.size, (768, 768))
            self.assertEqual(image.info, {})

    def test_coverage_and_geometry(self):
        layouts, lane_counts, types, states, queues, absent, barriers = set(), set(), set(), set(), set(), set(), set()
        for seed in range(256):
            scene = make_scene(seed)
            validate_scene(scene)
            layouts.add(scene["layout"])
            lane_counts.add(scene["lanes_per_approach"])
            absent.update(set(ARMS)-set(scene["approaches"]))
            for arm in scene["approaches"].values():
                states.add(arm["signal"]["state"])
                for lane in arm["lanes"]:
                    queues.add(len(lane["vehicles"]))
                    barriers.add(bool(lane["obstruction"]))
                    types.update(v["type"] for v in lane["vehicles"])
        self.assertEqual(layouts, {"three-way","four-way"})
        self.assertEqual(lane_counts, {1,2})
        self.assertEqual(types, set(SHAPES))
        self.assertEqual(states, set(SIGNALS))
        self.assertEqual(absent,set(ARMS))
        self.assertEqual(queues,set(range(6)))
        self.assertEqual(barriers,{True,False})

    def test_annotation_pixels_are_present(self):
        # Externally examine the submitted PNG using annotation rectangles.
        signals = dict(zip(SIGNALS, ("#fa6559","#ffcb59","#55e399")))
        def rgb(value):
            return bytes.fromhex(value[1:])
        def crop_palette(image, box):
            x,y,x1,y1 = box
            return {bytes(c) for _,c in image.crop((x,y,x1+1,y1+1)).getcolors(4096)}
        for seed in (1,5,7,33,951):
            scene = make_scene(seed)
            image = Image.open(BytesIO(render_scene(scene)))
            for arm in scene["approaches"].values():
                signal = arm["signal"]
                palette = crop_palette(image,signal["bbox"])
                self.assertEqual({rgb(color) for color in signals.values()} & palette,
                                 {rgb(signals[signal["state"]])})
                for lane in arm["lanes"]:
                    if lane["obstruction"]:
                        self.assertIn(rgb("#e78044"),crop_palette(image,lane["obstruction"]["bbox"]))
                    for vehicle in lane["vehicles"]:
                        self.assertIn(rgb(vehicle["color"]),crop_palette(image,vehicle["bbox"]))

    def test_rejects_mutated_geometry_and_missing_evidence(self):
        scene = make_scene(5)
        def visit(candidate):
            return candidate["approaches"]["north"]["lanes"][0]["vehicles"][0]
        for name, value in [("id","duplicate"),("type","bus"),("heading","east"),("bbox",[0,0,9,20])]:
            changed = copy.deepcopy(scene)
            visit(changed)[name] = value
            with self.assertRaises(ValueError):
                render_scene(changed)
        del scene["approaches"]["north"]["signal"]
        with self.assertRaises(ValueError):
            validate_scene(scene)


if __name__ == "__main__":
    unittest.main()
