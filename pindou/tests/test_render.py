# -*- coding: utf-8 -*-
import csv
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pindou.cli import main  # noqa: E402
from pindou.grid import Grid  # noqa: E402
from pindou import palette  # noqa: E402
from pindou.render import cell_size, export_all, render_chart  # noqa: E402

PRESET = ROOT / "presets" / "penguin_50.txt"
FIXTURE = ROOT / "tests" / "fixtures" / "penguin_50.png"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class RenderTest(unittest.TestCase):
    def setUp(self):
        self.grid = Grid.from_text(PRESET)
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_export_produces_all_artifacts(self):
        paths = export_all(self.grid, self.out, slug="t", title="测试")
        for key in ("chart", "product", "art", "preview", "codes", "grid"):
            self.assertTrue(paths[key].exists(), key)
            self.assertIn("50x50", paths[key].name)
            self.assertIn(self.grid.digest(), paths[key].name)

    def test_art_matches_fixture(self):
        paths = export_all(self.grid, self.out, slug="t", title="测试")
        self.assertEqual(sha(paths["art"]), sha(FIXTURE))

    def test_deterministic(self):
        a = export_all(self.grid, self.out, slug="t", title="测试")
        first = {k: sha(v) for k, v in a.items()}
        b = export_all(self.grid, self.out, slug="t", title="测试")
        second = {k: sha(v) for k, v in b.items()}
        self.assertEqual(first, second)

    def test_csv_schema_and_sum(self):
        paths = export_all(self.grid, self.out, slug="t", title="测试")
        rows = list(csv.reader(paths["codes"].open(encoding="utf-8-sig")))
        self.assertEqual(rows[0][0], "色号")
        self.assertEqual(rows[0][-1], "用量(颗)")
        self.assertIn("COCO", rows[0])
        self.assertEqual(rows[-1][0], "合计")
        self.assertEqual(int(rows[-1][-1]), self.grid.total())

    def test_cells_are_filled_with_bead_color(self):
        from PIL import Image
        import numpy as np

        g = Grid(2, 2, [["D10", "E8"], ["C27", "H2"]], group=1)
        out = render_chart(g, self.out / "fill.png", title="fill", cell=40)
        a = np.asarray(Image.open(out).convert("RGB"))
        flat = a.reshape(-1, 3)
        for code in ("D10", "E8", "C27"):
            rgb = tuple(int(palette.brand("MARD").get(code).hex[i:i + 2], 16) for i in (1, 3, 5))
            self.assertTrue((flat == np.array(rgb)).all(1).any(), f"{code} 没有填色")

    def test_chart_size_adapts(self):
        small = Grid.from_text(PRESET).resized("30")
        big = Grid.from_text(PRESET).resized("100")
        self.assertGreaterEqual(cell_size(*small.size), cell_size(*big.size))
        p1 = render_chart(small, self.out / "s.png", title="s")
        p2 = render_chart(big, self.out / "b.png", title="b")
        from PIL import Image

        w1, h1 = Image.open(p1).size
        w2, h2 = Image.open(p2).size
        self.assertGreater(w1, 0)
        self.assertGreater(w2, 0)
        self.assertGreater(h1, 0)
        self.assertGreater(h2, 0)

    def test_cli_render_end_to_end(self):
        code = main(["render", str(PRESET), "--out", str(self.out), "--title", "e2e"])
        self.assertEqual(code, 0)
        names = [p.name for p in self.out.glob("*.png")]
        self.assertEqual(len(names), 4)
        self.assertTrue(any(n.endswith("_chart.png") for n in names))
        self.assertTrue(any(p.name.endswith("_codes.csv") for p in self.out.iterdir()))

    def test_cli_from_image(self):
        code = main([
            "from-image", str(FIXTURE), "--size", "30", "--colors", "6",
            "--out", str(self.out), "--title", "auto",
        ])
        self.assertEqual(code, 0)
        self.assertTrue(any(p.name.startswith("auto_30x30_") for p in self.out.glob("*.png")))


if __name__ == "__main__":
    unittest.main()
