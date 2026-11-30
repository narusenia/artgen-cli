import io
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

from PIL import Image

from artgen import compose, gen, project


def png(color, size=(16, 16), mode="RGB") -> bytes:
    b = io.BytesIO()
    Image.new(mode, size, color).save(b, "PNG")
    return b.getvalue()


class ComposeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / "artgen.toml").write_text('out = "out"\n')
        self.p = project.load(root / "artgen.toml")

    def tearDown(self):
        self.tmp.cleanup()

    def test_place_puts_the_bottom_centre_and_scales_by_height(self):
        bg = Image.new("RGB", (100, 100), "white")
        ch = Image.new("RGBA", (10, 20), (255, 0, 0, 255))
        out = compose.place(bg, ch, 0.5, 1.0, 0.5)
        self.assertEqual((out.getpixel((50, 99)), out.getpixel((38, 99))), ((255, 0, 0), (255, 0, 0)))
        self.assertEqual(out.getpixel((50, 49)), (255, 255, 255))  # 50 px tall from the bottom
        self.assertEqual(out.getpixel((30, 99)), (255, 255, 255))  # 25 px wide around x = 50

    def test_stages_share_one_session_and_the_blend_follows_the_character(self):
        calls = []

        @contextmanager
        def session(project, gpu, backend, wanted):
            def call(wf, inputs):
                calls.append(wf)
                n = next((x["inputs"]["batch_size"] for x in wf.values() if x["class_type"] == "EmptyLatentImage"), 1)
                return [(f"artgen_{i}.png", png((0, 0, 255))) for i in range(n)]
            yield call

        spec = {"background": {"workflow": "krea2_t2i", "prompt": "a shrine", "n": 2},
                "character": {"workflow": "anima_t2i", "prompt": "1girl", "n": 2, "artists": "@a"}, "tag": "t"}
        with mock.patch.object(gen, "_session", session):
            dest = compose.run(self.p, spec, "T4", backend="local")
        names = sorted(f.name for f in dest.iterdir())
        self.assertEqual([n for n in names if n.startswith("blend")], ["blend_0.png", "blend_1.png"])
        self.assertIn("composite_1.png", names)
        blend = calls[-1]
        self.assertEqual(blend["4"]["inputs"]["unet_name"], "split_files/diffusion_models/anima-base-v1.0.safetensors")
        self.assertEqual(blend["3"]["inputs"]["denoise"], 0.3)
        self.assertIn("33", blend)  # the character's artists carry over
        self.assertNotIn("70", blend)  # but not its cut-out

    def test_plan_refuses_bad_specs(self):
        for spec in ({"background": {"file": "a.png"}}, {"background": {"file": "a.png", "n": 2}, "character": {"file": "b.png"}},
                     {"background": {"file": "a.png"}, "character": {"file": "b.png"}}):
            with self.assertRaises(SystemExit):
                compose.plan(self.p, spec)


    def test_files_counts_and_blend_pass(self):
        root = self.p.root
        Image.new("RGB", (8, 8)).save(root / "bg.png")
        Image.new("RGBA", (8, 8), (0, 0, 0, 255)).save(root / "opaque.png")
        stages = compose.plan(self.p, {"background": {"file": "bg.png"}, "character": {"file": "opaque.png"}, "blend": {"prompt": "x"}})
        self.assertEqual(stages["character"]["cutout"]["workflow"], "post")  # RGBA but nothing transparent
        with self.assertRaises(SystemExit):  # 2 backgrounds, 1 character
            compose.plan(self.p, {"background": {"prompt": "a", "n": 2}, "character": {"prompt": "b", "n": 1}})
        stages = compose.plan(self.p, {"background": {"prompt": "a"}, "character": {"workflow": "anima_hires_detailer", "prompt": "b"}, "seed": 7})
        self.assertEqual((stages["blend"]["workflow"], stages["blend"]["seed"]), ("anima_t2i", 7))

    def test_sample_plans(self):
        import json

        spec = json.loads((Path(__file__).parent.parent / "examples" / "compose.json").read_text())
        self.assertEqual(compose.plan(self.p, spec)["blend"]["workflow"], "anima_t2i")


if __name__ == "__main__":
    unittest.main()
