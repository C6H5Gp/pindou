# -*- coding: utf-8 -*-
"""渲染：拼豆图纸（5×5 分组）、成品图、放大预览、色号表 CSV。"""
from __future__ import annotations

import csv
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import palette
from .grid import Grid

FONT_CANDIDATES = (
    "/system/fonts/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)

PAPER = (255, 255, 255)
INK = (24, 24, 24)
MUTED = (128, 128, 128)
EMPTY_CELL = (240, 240, 240)
MAJOR = (110, 110, 110)
MINOR = (222, 222, 222)

SYMBOLS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"


def find_font(size: int, custom: str | None = None) -> ImageFont.FreeTypeFont:
    for path in ([custom] if custom else []) + list(FONT_CANDIDATES):
        if path and Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def cell_size(width: int, height: int) -> int:
    # 目标：整图约 2600px 宽，手机上放大也清楚
    return max(10, min(44, 2600 // (width + 6), 2200 // (height + 6)))


def _body(x: int, y: int, w: int, h: int) -> tuple[int, int, int, int]:
    return (x, y, x + w, y + h)


def _text_color(hex_value: str) -> tuple[int, int, int]:
    r, g, b = palette.hex_to_rgb(hex_value)
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    if lum < 105:
        return (255, 255, 255)
    if hex_value.upper() == "#FFFFFF":
        return (200, 200, 200)
    return (30, 30, 30)


def _label_mode(grid: Grid, cell: int, requested: str) -> str:
    if requested != "auto":
        return requested
    longest = max((len(c) for c in grid.counts()), default=2)
    return "codes" if cell >= 22 and longest <= 4 else "symbols"


def render_chart(grid: Grid, out_path: Path, *, title: str, cell: int | None = None,
                 label: str = "auto", axis: bool = True, font: str | None = None,
                 board: int | None = None, origin: tuple[int, int] = (0, 0),
                 full_size: tuple[int, int] | None = None) -> Path:
    cell = cell or cell_size(grid.width, grid.height)
    mode = _label_mode(grid, cell, label)
    codes = grid.all_codes()
    counts = grid.counts()
    symbol_of = {c: SYMBOLS[i % len(SYMBOLS)] for i, c in enumerate(codes)} if mode == "symbols" else {}

    k = max(1.0, cell / 24.0)          # 大格子时同步放大字号与间距
    f_title, f_sub = find_font(int(30 * k), font), find_font(int(16 * k), font)
    f_cell = find_font(max(10, int(cell * 0.5)), font)
    f_head, f_row = find_font(int(17 * k), font), find_font(int(18 * k), font)
    f_small = find_font(int(14 * k), font)
    f_axis = find_font(int(13 * k), font)

    pad = int(24 * k)
    axis_pad = int(22 * k) if axis else 0
    gw, gh = grid.width * cell, grid.height * cell
    grid_x, grid_y = pad + axis_pad, pad + int(42 * k) + axis_pad
    content_w = grid_x + gw + pad

    # 图例列宽
    cross = {c: palette.cross_ref(c, grid.brand) for c in codes}
    brand_names = [b for b in palette.BRANDS if b != grid.brand]
    name_w = max((f_row.getlength(_name_of(c, grid.hex_of(c))) for c in codes), default=40) + int(52 * k)
    code_w = max(f_row.getlength(grid.brand), max((f_row.getlength(c) for c in codes), default=20)) + int(34 * k)
    brand_w = []
    for b in brand_names:
        widest = max(
            [f_row.getlength(cross[c][b]["code"]) + (10 if cross[c][b]["approx"] else 0) for c in codes]
            + [f_head.getlength(b)]
        )
        brand_w.append(widest + int(28 * k))
    count_w = f_row.getlength("9999 颗") + int(30 * k)
    legend_w = name_w + code_w + sum(brand_w) + count_w
    width = int(max(content_w, legend_w + pad * 2))

    row_h = int(30 * k)
    rows_h = int(46 * k) + len(codes) * row_h
    note_lines = _notes(grid, codes)
    height = int(grid_y + gh + int(34 * k) + rows_h + int(22 * k) + int(22 * k) * len(note_lines) + pad)

    img = Image.new("RGB", (width, height), PAPER)
    d = ImageDraw.Draw(img)

    # 标题
    d.text((pad, pad + 14), title, font=f_title, fill=INK, anchor="lm")
    if full_size:
        d.text((width - pad, pad + 18), f"(整图 {full_size[0]}×{full_size[1]} 的局部)",
               font=f_sub, fill=MUTED, anchor="rm")
    else:
        extra = f"（含透明豆 {counts.get('H1', 0)} 颗）" if counts.get("H1") else ""
        d.text(
            (width - pad, pad + 18),
            f"{grid.width} × {grid.height} · {grid.total()} 颗{extra} · 5×5 一组 · 色号 {grid.brand}",
            font=f_sub, fill=MUTED, anchor="rm",
        )

    # 底板
    d.rectangle(_body(grid_x, grid_y, gw, gh), fill=EMPTY_CELL)

    # 单元格
    for y in range(grid.height):
        for x in range(grid.width):
            code = grid.cells[y][x]
            if not code:
                continue
            hex_value = grid.hex_of(code)
            x0, y0 = grid_x + x * cell, grid_y + y * cell
            d.rectangle(_body(x0, y0, cell, cell), fill=palette.hex_to_rgb(hex_value))
            if code == "H1":  # 透明豆：棋盘格底纹，表示珠子是透明的
                d.rectangle(_body(x0, y0, cell, cell), fill=(250, 250, 250))
                half = cell / 2
                for (cx0, cy0) in ((0, 0), (half, half)):
                    d.rectangle([x0 + cx0, y0 + cy0, x0 + cx0 + half, y0 + cy0 + half],
                                fill=(241, 241, 241))
                continue
            if mode == "none":
                continue
            text = code if mode == "codes" else symbol_of[code]
            if mode == "codes" and f_cell.getlength(text) > cell - 3:
                text = symbol_of[code]
            fill = _text_color(hex_value)
            if mode == "symbols" and hex_value.upper() == "#FFFFFF":
                fill = (150, 150, 150)
            d.text((x0 + cell / 2, y0 + cell / 2 + 1), text, font=f_cell,
                   fill=fill, anchor="mm")

    # 网格线：画在透明层上再合成，深浅底色都看得见
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    minor_color = (210, 210, 210, 95)
    major_color = (200, 200, 200, 185)
    for i in range(grid.width + 1):
        x = grid_x + i * cell
        if i % grid.group == 0:
            od.line([x, grid_y, x, grid_y + gh], fill=major_color, width=2)
        else:
            od.line([x, grid_y, x, grid_y + gh], fill=minor_color, width=1)
    for j in range(grid.height + 1):
        y = grid_y + j * cell
        if j % grid.group == 0:
            od.line([grid_x, y, grid_x + gw, y], fill=major_color, width=2)
        else:
            od.line([grid_x, y, grid_x + gw, y], fill=minor_color, width=1)
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    d = ImageDraw.Draw(img)
    d.rectangle(_body(grid_x, grid_y, gw, gh), outline=(255, 255, 255, 255) if _is_dark(grid) else INK, width=3)

    # 拼豆板分格
    if board:
        for i in range(board, grid.width, board):
            x = grid_x + i * cell
            d.line([x, grid_y, x, grid_y + gh], fill=(210, 120, 120), width=2)
        for j in range(board, grid.height, board):
            y = grid_y + j * cell
            d.line([grid_x, y, grid_x + gw, y], fill=(210, 120, 120), width=2)

    # 组号坐标
    if axis:
        for i in range(0, grid.width, grid.group):
            cx = grid_x + (i + grid.group / 2) * cell
            d.text((cx, grid_y - int(12 * k)), _group_label((origin[0] + i) // grid.group), font=f_axis,
                   fill=MUTED, anchor="mm")
        for j in range(0, grid.height, grid.group):
            cy = grid_y + (j + grid.group / 2) * cell
            d.text((grid_x - int(12 * k), cy), str((origin[1] + j) // grid.group + 1), font=f_axis,
                   fill=MUTED, anchor="mm")

    # 对照表
    ly = grid_y + gh + int(34 * k)
    d.line([pad, ly - 14, width - pad, ly - 14], fill=(215, 215, 215), width=1)
    x = pad
    d.text((x, ly), "颜色", font=f_head, fill=MUTED)
    x += name_w
    d.text((x, ly), grid.brand, font=f_head, fill=MUTED)
    x += code_w
    for b, w in zip(brand_names, brand_w):
        d.text((x, ly), b, font=f_head, fill=MUTED)
        x += w
    d.text((x, ly), "用量", font=f_head, fill=MUTED)

    for i, code in enumerate(codes):
        y = ly + int(34 * k) + i * row_h
        r, g, b = palette.hex_to_rgb(grid.hex_of(code))
        d.rounded_rectangle((pad, y - int(11 * k), pad + int(34 * k), y + int(13 * k)), radius=5,
                            fill=(r, g, b), outline=(180, 180, 180))
        if code == "H1":
            d.line([pad + 4, y + 12, pad + int(34 * k) - 4, y - 10], fill=(220, 80, 80), width=2)
        if mode == "symbols":
            d.text((pad + 17, y + 2), symbol_of[code], font=f_row,
                   fill=(150, 150, 150) if grid.hex_of(code).upper() == "#FFFFFF" else _text_color(grid.hex_of(code)),
                   anchor="mm")
        d.text((pad + int(44 * k), y + 1), _name_of(code, grid.hex_of(code)), font=f_row, fill=INK, anchor="lm")
        x = pad + name_w
        d.text((x, y + 1), code, font=f_row, fill=INK, anchor="lm")
        x += code_w
        for name, w in zip(brand_names, brand_w):
            info = cross[code][name]
            text = info["code"] + ("~" if info["approx"] and info["code"] != "—" else "")
            d.text((x, y + 1), text, font=f_row,
                   fill=(150, 150, 150) if info["approx"] else INK, anchor="lm")
            x += w
        d.text((x, y + 1), f"{counts.get(code, 0)} 颗", font=f_row, fill=INK, anchor="lm")

    # 脚注
    ny = ly + int(34 * k) + len(codes) * row_h + int(18 * k)
    for line in note_lines:
        d.text((pad, ny), line, font=f_small, fill=(150, 150, 150))
        ny += int(22 * k)

    img.save(out_path)
    return out_path


def _is_dark(grid: Grid) -> bool:
    """整体偏暗的图案，用反色边框/文字更清楚。"""
    total = max(1, grid.total())
    dark = 0
    for code, n in grid.counts().items():
        r, g, b = palette.hex_to_rgb(grid.hex_of(code))
        if 0.299 * r + 0.587 * g + 0.114 * b < 90:
            dark += n
    return dark / total > 0.6


def _group_label(index: int) -> str:
    letters = ""
    n = index
    while True:
        letters = chr(ord("A") + n % 26) + letters
        n = n // 26 - 1
        if n < 0:
            break
    return letters


def color_name(hex_value: str) -> str:
    """按 HEX 给中文近似色名（含浅色的色相判断）。"""
    import colorsys

    r, g, b = (c / 255 for c in palette.hex_to_rgb(hex_value))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    hue = h * 360
    if v < 0.12:
        return "黑"
    if s < 0.05:
        if v > 0.94:
            return "白"
        if v > 0.85:
            return "米白"
        if v > 0.6:
            return "浅灰"
        if v > 0.3:
            return "中灰"
        return "深灰"
    # 有色相：先分色系，再按明度加前缀
    if hue < 15 or hue >= 345:
        base = "红"
    elif hue < 45:
        base = "橙"
    elif hue < 70:
        base = "黄"
    elif hue < 100:
        base = "黄绿"
    elif hue < 160:
        base = "绿"
    elif hue < 200:
        base = "青"
    elif hue < 250:
        base = "蓝"
    elif hue < 290:
        base = "紫"
    elif hue < 330:
        base = "紫红"
    else:
        base = "粉"
    if v >= 0.88 and s <= 0.22:
        return "淡" + base
    if v <= 0.45:
        return "深" + base
    return base


def _name_of(code: str, hex_value: str | None = None) -> str:
    if code == "H1":
        return "透明"
    return color_name(hex_value) if hex_value else code


def _notes(grid: Grid, codes: list[str]) -> list[str]:
    pairs = []
    for code in codes:
        alts = palette.brand(grid.brand).alternatives(code, max_delta=8)
        if alts:
            pairs.append(f"{code}→{alts[0][0].code}")
        if len(pairs) >= 5:
            break
    notes = []
    if pairs:
        notes.append("近似可替：" + "、".join(pairs))
    if "H1" in grid.counts():
        notes.append("H1 = 透明豆：透明珠子，照常放，会透出底板颜色（不是空格）。")
    notes.append("色号取自 MARD/COCO/漫漫/盼盼/咪小窝 公开色卡；带 ~ 为就近近似，以实物色卡为准。")
    return notes


def render_art(grid: Grid, out_path: Path, *, scale: int | None = None) -> Path:
    scale = scale or max(1, 800 // max(grid.width, grid.height))
    img = Image.new("RGBA", (grid.width, grid.height), (0, 0, 0, 0))
    px = img.load()
    for y in range(grid.height):
        for x in range(grid.width):
            code = grid.cells[y][x]
            if code and code != "H1":
                px[x, y] = palette.hex_to_rgb(grid.hex_of(code)) + (255,)
    img.save(out_path)
    return out_path


def render_preview(grid: Grid, out_path: Path, *, background=(255, 255, 255),
                   size: int = 800) -> Path:
    art = Image.new("RGBA", (grid.width, grid.height), (0, 0, 0, 0))
    px = art.load()
    for y in range(grid.height):
        for x in range(grid.width):
            code = grid.cells[y][x]
            if code and code != "H1":
                px[x, y] = palette.hex_to_rgb(grid.hex_of(code)) + (255,)
    bg = Image.new("RGBA", (size, size), tuple(background) + (255,))
    big = art.resize((size, size), Image.NEAREST)
    bg.alpha_composite(big)
    bg.convert("RGB").save(out_path)
    return out_path


def render_product(grid: Grid, out_path: Path, *, title: str, font: str | None = None,
                   art_size: int = 760) -> Path:
    codes = grid.all_codes()
    counts = grid.counts()
    f_title, f_small, f_row = find_font(28, font), find_font(15, font), find_font(18, font)

    art = Image.new("RGBA", (grid.width, grid.height), (0, 0, 0, 0))
    px = art.load()
    for y in range(grid.height):
        for x in range(grid.width):
            code = grid.cells[y][x]
            if code and code != "H1":
                px[x, y] = palette.hex_to_rgb(grid.hex_of(code)) + (255,)
    bg = Image.new("RGBA", (art_size, art_size), (255, 255, 255, 255))
    bg.alpha_composite(art.resize((art_size, art_size), Image.NEAREST))

    legend_w = 300
    width, height = 20 + art_size + 20 + legend_w, max(art_size + 40, 120 + len(codes) * 52)
    img = Image.new("RGB", (width, height), PAPER)
    d = ImageDraw.Draw(img)
    img.paste(bg.convert("RGB"), (20, 20))
    d.text((20 + art_size + 30, 26), title, font=f_title, fill=INK)
    d.text((20 + art_size + 30, 64), "拼豆 / 像素画", font=f_small, fill=MUTED)
    for i, code in enumerate(codes):
        y = 120 + i * 52
        r, g, b = palette.hex_to_rgb(grid.hex_of(code))
        d.rounded_rectangle((20 + art_size + 30, y, 20 + art_size + 68, y + 38), radius=6,
                            fill=(r, g, b), outline=(170, 170, 170))
        d.text((20 + art_size + 80, y + 1), code, font=f_row, fill=INK)
        d.text((20 + art_size + 80, y + 21), f"{counts.get(code, 0)} 颗", font=f_small, fill=MUTED)
    img.save(out_path)
    return out_path


def write_csv(grid: Grid, out_path: Path) -> Path:
    codes = grid.all_codes()
    counts = grid.counts()
    cross = {c: palette.cross_ref(c, grid.brand) for c in codes}
    brand_names = [b for b in palette.BRANDS if b != grid.brand]
    with open(out_path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["色号", "颜色", "HEX", *brand_names, "用量(颗)"])
        for code in codes:
            row = [code, _name_of(code, grid.hex_of(code)), grid.hex_of(code)]
            for b in brand_names:
                info = cross[code][b]
                row.append(info["code"] + ("~" if info["approx"] and info["code"] != "—" else ""))
            row.append(counts.get(code, 0))
            w.writerow(row)
        w.writerow(["合计", "", "", *["" for _ in brand_names], sum(counts.values())])
    return out_path


def export_all(grid: Grid, out_dir: Path, *, slug: str, title: str, cell: int | None = None,
               label: str = "auto", axis: bool = True, font: str | None = None,
               board: int | None = None) -> dict[str, Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{slug}_{grid.width}x{grid.height}_{grid.digest()}"
    paths = {
        "chart": out_dir / f"{stem}_chart.png",
        "product": out_dir / f"{stem}_product.png",
        "art": out_dir / f"{stem}_art.png",
        "preview": out_dir / f"{stem}_preview.png",
        "codes": out_dir / f"{stem}_codes.csv",
        "grid": out_dir / f"{stem}.txt",
    }
    render_chart(grid, paths["chart"], title=title, cell=cell, label=label,
                 axis=axis, font=font, board=board)
    render_product(grid, paths["product"], title=title, font=font)
    render_art(grid, paths["art"])
    render_preview(grid, paths["preview"])
    write_csv(grid, paths["codes"])
    grid.save(paths["grid"])
    return paths


def export_tiles(grid: Grid, out_dir: Path, *, slug: str, title: str, tile: int = 50,
                 cell: int = 30, font: str | None = None) -> list[Path]:
    """把大图切成 tile×tile 的小张图纸，坐标沿用整图（A-J、1-10…），便于逐块拼。"""
    from .grid import Grid as _Grid

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cols = (grid.width + tile - 1) // tile
    rows = (grid.height + tile - 1) // tile
    paths = []
    n = 0
    for ry in range(rows):
        for rx in range(cols):
            n += 1
            ox, oy = rx * tile, ry * tile
            w = min(tile, grid.width - ox)
            h = min(tile, grid.height - oy)
            sub = _Grid(w, h, [row[ox:ox + w] for row in grid.cells[oy:oy + h]],
                        group=grid.group, brand=grid.brand)
            x0, x1 = _group_label(ox // grid.group), _group_label((ox + w - 1) // grid.group)
            y0, y1 = oy // grid.group + 1, (oy + h - 1) // grid.group + 1
            out = out_dir / f"{slug}_{grid.width}x{grid.height}_{grid.digest()}_p{n}_{x0}{y0}-{x1}{y1}.png"
            render_chart(sub, out, title=f"{title}  {n}/{cols * rows}  列 {x0}–{x1} · 行 {y0}–{y1}",
                         cell=cell, label="symbols" if cell < 26 else "auto",
                         font=font, origin=(ox, oy), full_size=(grid.width, grid.height))
            paths.append(out)
    return paths
