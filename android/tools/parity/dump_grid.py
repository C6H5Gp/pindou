# -*- coding: utf-8 -*-
"""用原版 Python 核心解析全部预设，输出与 dump_grid.cjs 同结构的 JSON。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "pindou"))

from pindou.grid import Grid  # noqa: E402

PRESET_DIR = ROOT / "pindou" / "presets"


def main() -> int:
    out = []
    for path in sorted(PRESET_DIR.glob("*.txt")):
        grid = Grid.from_text(path)
        out.append({
            "file": path.name,
            "w": grid.width,
            "h": grid.height,
            "group": grid.group,
            "brand": grid.brand,
            "total": grid.total(),
            "digest": grid.digest(),
            "counts": grid.counts(),
        })
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
