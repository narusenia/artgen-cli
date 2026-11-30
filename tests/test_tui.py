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


if __name__ == "__main__":
    unittest.main()
