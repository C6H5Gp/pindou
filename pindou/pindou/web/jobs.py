# -*- coding: utf-8 -*-
"""网页任务的生成逻辑：参数校验 → 网格 → 渲染 → 清单。

与 CLI 共用 pindou.grid / pindou.render，不重复实现算法。
"""
from __future__ import annotations

import base64
import io
import shutil
import tempfile
import threading
import time
from pathlib import Path

from PIL import Image

from .. import palette, render
from ..grid import Grid, align_size, parse_size

MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_SIDE = 200
MIN_COLORS, MAX_COLORS = 2, 24
RENDER_LOCK = threading.Lock()          # 渲染是 CPU 密集，串行跑，别把手机打满
KEEP_JOBS = 40


class BadRequest(Exception):
    """参数/输入不合法，返回 400。"""


# ---------------------------------------------------------------- 预设

def presets_dir(root: Path) -> Path:
    return Path(root) / "presets"


def list_presets(root: Path, out_root: Path) -> list[dict]:
    items = []
    for path in sorted(presets_dir(root).glob("*.txt")):
        try:
            grid = Grid.from_text(path)
        except Exception:
            continue
        items.append({
            "file": path.name,
            "title": path.stem,
            "size": f"{grid.width}x{grid.height}",
            "group": grid.group,
            "brand": grid.brand,
            "total": grid.total(),
            "colors": len(grid.counts()),
            "thumb": _thumb(grid, out_root),
        })
    return items


def _thumb(grid: Grid, out_root: Path) -> str:
    """预设缩略图（按内容哈希缓存）。"""
    thumbs = Path(out_root) / "_thumbs"
    thumbs.mkdir(parents=True, exist_ok=True)
    name = f"{grid.width}x{grid.height}-{grid.digest()}.png"
    path = thumbs / name
    if not path.exists():
        render.render_preview(grid, path, size=240)
    return f"/files/_thumbs/{name}"


# ---------------------------------------------------------------- 生成

def _slug(text: str) -> str:
    """只保留 ASCII，避免中文文件名在 URL 里出问题。"""
    keep = [c if (c.isascii() and (c.isalnum() or c in "-_")) else "-" for c in str(text).strip()]
    slug = "".join(keep).strip("-").lower()
    slug = "-".join(part for part in slug.split("-") if part)
    return slug[:24] or "pattern"


def _decode_image(data_url: str) -> Image.Image:
    if not data_url:
        raise BadRequest("没有收到图片数据")
    payload = data_url.split(",", 1)[-1]
    try:
        raw = base64.b64decode(payload, validate=False)
    except Exception as exc:  # noqa: BLE001
        raise BadRequest("图片 base64 解码失败") from exc
    if len(raw) > MAX_IMAGE_BYTES:
        raise BadRequest(f"图片太大（>{MAX_IMAGE_BYTES // 1024 // 1024}MB）")
    try:
        img = Image.open(io.BytesIO(raw))
        img.load()
    except Exception as exc:  # noqa: BLE001
        raise BadRequest("无法识别这张图片（支持 png/jpg/webp）") from exc
    img = img.convert("RGBA")
    if max(img.size) > 2000:      # 超大图先缩，省时间
        ratio = 2000 / max(img.size)
        img = img.resize((max(1, int(img.width * ratio)), max(1, int(img.height * ratio))),
                         Image.LANCZOS)
    return img


def _build_grid(params: dict, root: Path) -> Grid:
    source = params.get("source") or {}
    kind = source.get("type", "preset")
    if kind == "upload":
        img = _decode_image(params.get("image", ""))
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as fh:
            img.save(fh.name, "PNG")
            tmp = Path(fh.name)
        try:
            grid = Grid.from_image(
                tmp,
                params.get("size") or "100",
                brand=params.get("brand") or palette.DEFAULT_BRAND,
                group=int(params.get("group") or 5),
                colors=int(params.get("colors") or 10),
                fit=params.get("fit") or "contain",
                bg=params.get("bg") or "auto",
            )
        finally:
            tmp.unlink(missing_ok=True)
        return grid

    name = Path(str(source.get("preset", ""))).name
    path = presets_dir(root) / name
    if not path.exists() or path.suffix != ".txt":
        raise BadRequest(f"预设不存在：{name or '(空)'}")
    grid = Grid.from_text(path)
    size = params.get("size")
    if size:
        tw, th = align_size(parse_size(size), grid.group)
        if (tw, th) != grid.size:
            grid = grid.resized(size, mode="area" if tw * th < grid.total() else "auto")
    return grid


def _summary(grid: Grid) -> list[dict]:
    counts = grid.counts()
    rows = []
    for code, n in counts.items():
        try:
            color = palette.brand(grid.brand).get(code)
            hex_value = color.hex
        except KeyError:
            hex_value = "#000000"
        try:
            cross = {
                b: f"{v['code']}{'~' if v['approx'] else ''}"
                for b, v in palette.cross_ref(code, grid.brand).items()
            }
        except KeyError:
            cross = {}
        rows.append({
            "code": code,
            "hex": hex_value,
            "name": render._name_of(code, hex_value),  # noqa: SLF001  (同包复用)
            "count": n,
            "cross": cross,
        })
    return rows


def _render_tiles(grid: Grid, out_dir: Path, tile: int, cell: int, title: str) -> list[dict]:
    from ..grid import Grid as _Grid

    cols = (grid.width + tile - 1) // tile
    rows = (grid.height + tile - 1) // tile
    out = []
    n = 0
    for ry in range(rows):
        for rx in range(cols):
            n += 1
            ox, oy = rx * tile, ry * tile
            w = min(tile, grid.width - ox)
            h = min(tile, grid.height - oy)
            sub = _Grid(w, h, [row[ox:ox + w] for row in grid.cells[oy:oy + h]],
                        group=grid.group, brand=grid.brand)
            x0 = render._group_label(ox // grid.group)          # noqa: SLF001
            x1 = render._group_label((ox + w - 1) // grid.group)  # noqa: SLF001
            y0 = oy // grid.group + 1
            y1 = (oy + h - 1) // grid.group + 1
            name = f"tile_{n}.png"
            render.render_chart(
                sub, out_dir / name,
                title=f"{title}  {n}/{cols * rows}  列 {x0}–{x1} · 行 {y0}–{y1}",
                cell=cell, label="auto", origin=(ox, oy),
                full_size=(grid.width, grid.height),
            )
            out.append({"url": name, "cols": f"{x0}–{x1}", "rows": f"{y0}–{y1}"})
    return out


def generate(params: dict, root: Path, out_root: Path) -> dict:
    started = time.time()
    title = (params.get("title") or "拼豆图纸").strip()[:40] or "拼豆图纸"
    brand = params.get("brand") or palette.DEFAULT_BRAND
    if brand not in palette.BRANDS:
        raise BadRequest(f"未知品牌：{brand}")

    grid = _build_grid(params, root)
    if grid.width > MAX_SIDE or grid.height > MAX_SIDE:
        raise BadRequest(f"尺寸太大（最多 {MAX_SIDE}×{MAX_SIDE}）")

    tile = int(params.get("tile") or 0)
    if tile and (tile < 20 or tile > 100):
        raise BadRequest("分块边长需在 20–100 之间")
    cell = int(params.get("cell") or 0)
    if cell and not (8 <= cell <= 64):
        raise BadRequest("格子像素需在 8–64 之间")

    source = params.get("source") or {}
    fallback = Path(str(source.get("preset", ""))).stem or "pattern"
    job = f"{_slug(title if title.isascii() else fallback)}-{grid.width}x{grid.height}-{grid.digest()}"
    job_dir = Path(out_root) / job
    job_dir.mkdir(parents=True, exist_ok=True)

    with RENDER_LOCK:
        render.render_chart(grid, job_dir / "chart.png", title=title,
                            cell=cell or None, label="auto")
        render.render_product(grid, job_dir / "product.png", title=title)
        render.render_art(grid, job_dir / "art.png")
        render.render_preview(grid, job_dir / "preview.png", size=1000)
        render.write_csv(grid, job_dir / "codes.csv")
        grid.save(job_dir / "grid.txt")
        tiles = _render_tiles(grid, job_dir, tile, cell or render.cell_size(grid.width, grid.height), title) if tile else []

    _cleanup(out_root)
    colors = _summary(grid)
    return {
        "job": job,
        "title": title,
        "size": f"{grid.width}x{grid.height}",
        "group": grid.group,
        "brand": grid.brand,
        "total": grid.total(),
        "colors": colors,
        "tiles": tiles,
        "files": {
            "chart": "chart.png",
            "product": "product.png",
            "art": "art.png",
            "preview": "preview.png",
            "codes": "codes.csv",
            "grid": "grid.txt",
        },
        "elapsed": round(time.time() - started, 2),
    }


def _cleanup(out_root: Path, keep: int = KEEP_JOBS) -> None:
    try:
        dirs = [p for p in Path(out_root).iterdir() if p.is_dir() and not p.name.startswith("_")]
    except FileNotFoundError:
        return
    if len(dirs) <= keep:
        return
    dirs.sort(key=lambda p: p.stat().st_mtime)
    for old in dirs[: len(dirs) - keep]:
        shutil.rmtree(old, ignore_errors=True)
