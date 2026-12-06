# -*- coding: utf-8 -*-
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pindou import palette  # noqa: E402
from pindou.grid import Grid, align_size, parse_size  # noqa: E402

PRESET = ROOT / "presets" / "penguin_50.txt"


class PaletteTest(unittest.TestCase):
    def test_size_parse(self):
        self.assertEqual(parse_size("50"), (50, 50))
        self.assertEqual(parse_size("29x40"), (29, 40))
        self.assertEqual(align_size((29, 31), 5), (30, 35))

    def test_h21_alias_matches_bottle_label(self):
        cross = palette.cross_ref("H21")
        self.assertEqual(cross["COCO"]["code"], "A11")
        self.assertEqual(cross["漫漫"]["code"], "G1")
        self.assertEqual(cross["盼盼"]["code"], "291")
        self.assertEqual(cross["咪小窝"]["code"], "276")

    def test_h2_white_cross(self):
        cross = palette.cross_ref("H2")
        self.assertEqual(cross["COCO"]["code"], "A01")
        self.assertEqual(cross["咪小窝"]["code"], "1")

    def test_far_color_not_faked(self):
        # COCO 里没有接近的深棕，不能硬凑一个号
        self.assertEqual(palette.cross_ref("F10")["COCO"]["code"], "—")

    def test_transparent_excluded(self):
        codes = [c.code for c, _ in palette.brand("MARD").nearest((252, 253, 255), limit=3)]
        self.assertNotIn("T1", codes)
        self.assertNotIn("H1", codes)

    def test_preferred_alternative(self):
        alts = palette.brand("MARD").alternatives("H2")
        self.assertEqual(alts[0][0].code, "H21")

    def test_unknown_code_raises(self):
        with self.assertRaises(KeyError):
            palette.brand("MARD").get("ZZ9")


class GridTest(unittest.TestCase):
    def setUp(self):
        self.grid = Grid.from_text(PRESET)

    def test_preset_roundtrip(self):
        again = Grid.from_text(self.grid.to_text())
        self.assertEqual(again.size, self.grid.size)
        self.assertEqual(again.cells, self.grid.cells)
        self.assertEqual(again.digest(), self.grid.digest())

    def test_total_count(self):
        self.assertEqual(self.grid.total(), 1261)
        counts = self.grid.counts()
        self.assertEqual(counts["H7"], 378)
        self.assertEqual(counts["H2"], 384)
        # 多色分层：至少 12 种豆
        self.assertGreaterEqual(len(counts), 12)

    def test_header_mismatch_raises(self):
        bad = "# size=10x10 group=5 codes=MARD\nH7 H7\n"
        with self.assertRaises(ValueError):
            Grid.from_text(bad)

    def test_hash_changes_with_content(self):
        before = self.grid.digest()
        changed = self.grid.copy()
        changed.cells[0][0] = "H7"
        self.assertNotEqual(changed.digest(), before)

    def test_resize_down_keeps_only_existing_codes(self):
        small = self.grid.resized("30")
        self.assertEqual(small.size, (30, 30))
        self.assertTrue(set(small.counts()) <= set(self.grid.counts()))
        self.assertLess(small.total(), self.grid.total())

    def test_resize_up_doubles(self):
        big = self.grid.resized("100", mode="area")
        self.assertEqual(big.size, (100, 100))
        self.assertEqual(big.cells[0][0], self.grid.cells[0][0])
        # 每格 2×2，颗数应约等于 4 倍
        self.assertGreater(big.total(), self.grid.total() * 3.8)

    def test_from_image_runs(self):
        src = ROOT / "tests" / "fixtures" / "penguin_50.png"
        grid = Grid.from_image(src, "40", colors=6, group=5)
        self.assertEqual(grid.size, (40, 40))
        self.assertGreater(grid.total(), 0)
        self.assertLessEqual(len(grid.counts()), 6)


if __name__ == "__main__":
    unittest.main()
