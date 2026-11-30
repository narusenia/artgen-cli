import tempfile
import unittest
from pathlib import Path

from artgen import tui


class TuiTest(unittest.TestCase):
    def test_folders_newest_first_and_marks_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            for name in ("20261130-100000_a", "20261130-110000_b", ".runs"):
                (out / name).mkdir()
            (out / "20261130-110000_b" / "1_0.png").write_bytes(b"")
            self.assertEqual([f.name for f in tui.folders(out)], ["20261130-110000_b", "20261130-100000_a"])
            self.assertEqual(len(tui.images(out / "20261130-110000_b")), 1)
            self.assertEqual(tui.marks(out), {})
            tui.mark(out, "20261130-100000_a", "yes")
            tui.mark(out, "20261130-110000_b", "no")
            tui.mark(out, "20261130-110000_b", None)
            self.assertEqual(tui.marks(out), {"20261130-100000_a": "yes"})
            self.assertEqual(tui.folders(Path(d, "missing")), [])


    def test_graph_hangs_from_the_output_and_shows_shared_nodes_once(self):
        import json
        from importlib.resources import files

        from rich.console import Console

        wf = json.loads(files("artgen").joinpath("workflows", "sdxl_txt2img.json").read_text())
        c = Console(width=200, record=True, color_system=None)
        c.print(tui.graph(wf, "sdxl_txt2img"))
        text = c.export_text()
        self.assertTrue(text.startswith("sdxl_txt2img"))
        self.assertIn("SaveImage #9", text)
        self.assertIn("model ← CheckpointLoaderSimple #4", text)
        self.assertEqual(text.count("CheckpointLoaderSimple #4  ckpt_name"), 1)  # the loader in full once
        self.assertIn("↑ CheckpointLoaderSimple #4", text)


if __name__ == "__main__":
    unittest.main()
