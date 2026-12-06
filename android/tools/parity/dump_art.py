# -*- coding: utf-8 -*-
"""用原版 Python 渲染成品图，输出 RGBA 的 sha256，供与 JS 版对比。"""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "pindou"))

from pindou.grid import Grid  # noqa: E402
from pindou.render import render_art  # noqa: E402

PRESET_DIR = ROOT / "pindou" / "presets"


def main() -> int:
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        for path in sorted(PRESET_DIR.glob("*.txt")):
            grid = Grid.from_text(path)
            art = Path(tmp) / (path.stem + ".png")
            render_art(grid, art)
            rgba = Image.open(art).convert("RGBA").tobytes()
            out.append({
                "file": path.name,
                "w": grid.width,
                "h": grid.height,
                "rgba_sha256": hashlib.sha256(rgba).hexdigest(),
            })
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
