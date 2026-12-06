# -*- coding: utf-8 -*-
"""pindou CLI：把图片或网格预设生成拼豆图纸。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import palette
from .grid import Grid, align_size, parse_size
from .render import export_all


def _slug(text: str) -> str:
    keep = [c if (c.isalnum() or c in "-_") else "-" for c in text.strip()]
    slug = "".join(keep).strip("-").lower()
    return slug or "pattern"


def _build(grid: Grid, args, title: str | None = None) -> int:
    title = title or Path(args.title or "拼豆图纸").stem
    slug = _slug(args.slug or title)
    paths = export_all(
        grid,
        Path(args.out),
        slug=slug,
        title=title,
        cell=args.cell,
        label=args.label,
        axis=not args.no_axis,
        font=args.font,
        board=args.board,
    )
    manifest = {
        "title": title,
        "size": f"{grid.width}x{grid.height}",
        "group": grid.group,
        "brand": grid.brand,
        "hash": grid.digest(),
        "total": grid.total(),
        "counts": grid.counts(),
        "files": {k: str(v) for k, v in paths.items()},
    }
    manifest_path = Path(args.out) / f"{slug}_{grid.width}x{grid.height}_{grid.digest()}.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    for key in ("chart", "product", "art", "preview", "codes", "grid", "manifest"):
        path = manifest_path if key == "manifest" else paths[key]
        print(path)
    return 0


def cmd_render(args) -> int:
    grid = Grid.from_text(args.preset)
    if args.size:
        grid = grid.resized(args.size, mode=args.resize_mode, align=not args.no_align)
    if args.group and args.group != grid.group:
        grid.group = args.group
    return _build(grid, args, title=args.title or Path(args.preset).stem)


def cmd_from_image(args) -> int:
    grid = Grid.from_image(
        args.image,
        args.size,
        brand=args.brand,
        group=args.group or 5,
        colors=args.colors,
        fit=args.fit,
        bg=args.bg,
        alpha_threshold=args.alpha_threshold,
        clean=not args.no_clean,
    )
    return _build(grid, args, title=args.title or Path(args.image).stem)


def cmd_resize(args) -> int:
    grid = Grid.from_text(args.preset)
    resized = grid.resized(args.size, mode=args.resize_mode, align=not args.no_align)
    resized.group = args.group or grid.group
    return _build(resized, args, title=args.title or f"{Path(args.preset).stem}_{args.size}")


def cmd_import_png(args) -> int:
    from PIL import Image
    import numpy as np

    img = Image.open(args.image).convert("RGBA")
    arr = np.asarray(img)
    brand = palette.brand(args.brand)
    cells = []
    for y in range(arr.shape[0]):
        row = []
        for x in range(arr.shape[1]):
            r, g, b, a = arr[y, x]
            if a < 8:
                row.append(None)
                continue
            match, _ = brand.nearest((int(r), int(g), int(b)), limit=1)[0]
            row.append(match.code)
        cells.append(row)
    grid = Grid(arr.shape[1], arr.shape[0], cells, group=args.group, brand=args.brand)
    out = Path(args.output)
    grid.save(out)
    print(f"{out}  ({grid.width}x{grid.height}, {grid.total()} 颗, hash={grid.digest()})")
    return 0


def cmd_palette(args) -> int:
    if args.code:
        color = palette.brand(args.brand).get(args.code)
        print(json.dumps(
            {
                "brand": args.brand,
                "code": color.code,
                "hex": color.hex,
                "rgb": list(color.rgb),
                "cross": palette.cross_ref(color.code, args.brand) if args.cross else None,
            },
            ensure_ascii=False,
            indent=1,
        ))
        return 0
    if args.match:
        rgb = palette.hex_to_rgb(args.match)
        for color, delta in palette.brand(args.brand).nearest(rgb, limit=args.limit):
            print(f"{color.code}\t{color.hex}\tΔE={delta:.1f}")
        return 0
    if args.list:
        for color in palette.brand(args.brand).colors:
            print(f"{color.code}\t{color.hex}")
        return 0
    print("需要 --code / --match / --list 之一", file=sys.stderr)
    return 2


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pindou", description="拼豆图纸生成器（5×5 分组网格）")
    sub = p.add_subparsers(dest="command", required=True)

    def common(sp):
        sp.add_argument("--out", default="out", help="输出目录（默认 out）")
        sp.add_argument("--title", help="图纸标题")
        sp.add_argument("--slug", help="文件名前缀（默认由标题生成）")
        sp.add_argument("--cell", type=int, help="单元格像素（默认按尺寸自适应）")
        sp.add_argument("--label", choices=["auto", "codes", "symbols", "none"], default="auto")
        sp.add_argument("--board", type=int, help="按实体拼豆板边长画分割线（如 29）")
        sp.add_argument("--no-axis", action="store_true", help="不画组号坐标")
        sp.add_argument("--font", help="中文字体路径")
        sp.add_argument("--group", type=int, default=None, help="分组边长，默认 5")
        sp.add_argument("--no-align", action="store_true", help="尺寸不吸附到分组整数倍")
        sp.add_argument("--resize-mode", choices=["auto", "area", "nearest"], default="auto")

    sp = sub.add_parser("render", help="由网格预设生成图纸")
    sp.add_argument("preset")
    sp.add_argument("--size", help="输出尺寸，如 30 或 30x40")
    common(sp)
    sp.set_defaults(func=cmd_render)

    sp = sub.add_parser("from-image", help="由图片生成图纸")
    sp.add_argument("image")
    sp.add_argument("--size", default="50")
    sp.add_argument("--brand", default=palette.DEFAULT_BRAND, choices=list(palette.BRANDS))
    sp.add_argument("--colors", type=int, default=10, help="最多用几种豆")
    sp.add_argument("--fit", choices=["contain", "cover", "stretch"], default="contain")
    sp.add_argument("--bg", choices=["auto", "white", "none"], default="auto")
    sp.add_argument("--alpha-threshold", type=float, default=0.5)
    sp.add_argument("--no-clean", action="store_true")
    common(sp)
    sp.set_defaults(func=cmd_from_image)

    sp = sub.add_parser("resize", help="把网格预设缩放到另一尺寸")
    sp.add_argument("preset")
    sp.add_argument("--size", required=True)
    common(sp)
    sp.set_defaults(func=cmd_resize)

    sp = sub.add_parser("import-png", help="把已有像素图（PNG）转成网格")
    sp.add_argument("image")
    sp.add_argument("--output", required=True)
    sp.add_argument("--brand", default=palette.DEFAULT_BRAND, choices=list(palette.BRANDS))
    sp.add_argument("--group", type=int, default=5)
    sp.set_defaults(func=cmd_import_png)

    sp = sub.add_parser("palette", help="查询色号")
    sp.add_argument("--brand", default=palette.DEFAULT_BRAND, choices=list(palette.BRANDS))
    sp.add_argument("--code", help="色号，如 H21")
    sp.add_argument("--cross", action="store_true", help="同时给出其它品牌对照")
    sp.add_argument("--match", help="按颜色找最近色，如 #FFFBE1")
    sp.add_argument("--limit", type=int, default=3)
    sp.add_argument("--list", action="store_true", help="列出该品牌全部色号")
    sp.set_defaults(func=cmd_palette)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
