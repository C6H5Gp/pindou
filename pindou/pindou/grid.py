# -*- coding: utf-8 -*-
"""网格模型：任意 W×H 的豆号网格，支持文本预设、图片转换、缩放。

文本预设格式（人类可读、可手改、可 diff）::

    # size=50x50 group=5 codes=MARD
    . . . H7 H7 ...
"""
from __future__ import annotations

import hashlib
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image

from . import palette

EMPTY = None
HEADER_RE = re.compile(r"^#\s*size=(\d+)x(\d+)\s+group=(\d+)\s+codes=(\S+)\s*$")


def parse_size(spec) -> tuple[int, int]:
    """'50' → (50,50)；'29x40' → (29,40)。"""
    if isinstance(spec, (tuple, list)):
        if len(spec) != 2:
            raise ValueError("尺寸需要 (宽, 高)")
        w, h = int(spec[0]), int(spec[1])
    else:
        text = str(spec).strip().lower().replace("*", "x")
        if "x" in text:
            left, right = text.split("x", 1)
            w, h = int(left), int(right)
        else:
            w = h = int(text)
    if w <= 0 or h <= 0:
        raise ValueError(f"尺寸必须为正: {spec!r}")
    return w, h


def align_size(size: tuple[int, int], group: int) -> tuple[int, int]:
    """把尺寸向上吸附到 group 的整数倍。"""
    w, h = size
    return (max(group, (w + group - 1) // group * group),
            max(group, (h + group - 1) // group * group))


@dataclass
class Grid:
    width: int
    height: int
    cells: list[list[str | None]]
    group: int = 5
    brand: str = palette.DEFAULT_BRAND
    meta: dict = field(default_factory=dict)

    # ---------- 基本属性 ----------
    def __post_init__(self):
        if len(self.cells) != self.height:
            raise ValueError(f"行数 {len(self.cells)} 与高度 {self.height} 不符")
        for y, row in enumerate(self.cells):
            if len(row) != self.width:
                raise ValueError(f"第 {y + 1} 行有 {len(row)} 列，应为 {self.width}")

    @property
    def size(self) -> tuple[int, int]:
        return (self.width, self.height)

    def get(self, x: int, y: int):
        if 0 <= x < self.width and 0 <= y < self.height:
            return self.cells[y][x]
        return EMPTY

    def counts(self) -> dict[str, int]:
        c = Counter(code for row in self.cells for code in row if code)
        return dict(c.most_common())

    def total(self) -> int:
        return sum(self.counts().values())

    def hex_of(self, code: str) -> str:
        return palette.brand(self.brand).get(code).hex

    def all_codes(self) -> list[str]:
        return list(self.counts())

    # ---------- 哈希 ----------
    def digest(self) -> str:
        payload = f"{self.width}x{self.height}|{self.brand}|" + "\n".join(
            " ".join(code or "." for code in row) for row in self.cells
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:8]

    # ---------- 文本读写 ----------
    def to_text(self) -> str:
        lines = [f"# size={self.width}x{self.height} group={self.group} codes={self.brand}"]
        lines.extend(" ".join(code or "." for code in row) for row in self.cells)
        return "\n".join(lines) + "\n"

    def save(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.to_text(), encoding="utf-8")
        return path

    @classmethod
    def from_text(cls, source: str | Path) -> "Grid":
        text = str(source)
        looks_like_path = "\n" not in text and len(text) < 512
        path = Path(text)
        if looks_like_path and path.exists():
            text = path.read_text(encoding="utf-8")
        header, rows = None, []
        for lineno, raw in enumerate(text.splitlines(), 1):
            line = raw.strip()
            if not line:
                continue
            if line.startswith("#"):
                m = HEADER_RE.match(line)
                if m:
                    header = (int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4))
                continue
            tokens = line.split()
            rows.append([None if t in (".", "-", "_") else t for t in tokens])
        if not rows:
            raise ValueError(f"{source}: 没有读到网格行")
        if header:
            w, h, group, brand = header
            if (w, h) != (len(rows[0]), len(rows)):
                raise ValueError(
                    f"{source}: 头部声明 {w}x{h}，实际 {len(rows[0])}x{len(rows)}"
                )
        else:
            w, h, group, brand = len(rows[0]), len(rows), 5, palette.DEFAULT_BRAND
        for i, row in enumerate(rows, 1):
            if len(row) != w:
                raise ValueError(f"{source}: 第 {i} 行有 {len(row)} 列，应为 {w}")
        return cls(w, h, rows, group=group, brand=brand)

    @classmethod
    def from_image(cls, source, size="50", *, brand=palette.DEFAULT_BRAND, group=5,
                   colors: int = 10, fit: str = "contain", bg: str = "auto",
                   alpha_threshold: float = 0.5, clean: bool = True) -> "Grid":
        return _from_image(
            Path(source), parse_size(size), brand=brand, group=group,
            colors=colors, fit=fit, bg=bg, alpha_threshold=alpha_threshold, clean=clean,
        )

    # ---------- 缩放 ----------
    def resized(self, size, *, mode: str = "auto", align: bool = True) -> "Grid":
        tw, th = parse_size(size)
        if align:
            tw, th = align_size((tw, th), self.group)
        if (tw, th) == self.size:
            return self.copy()
        down = tw * th < self.width * self.height
        use_area = mode == "area" or (mode == "auto" and down)
        if use_area:
            cells = _resize_area(self, tw, th)
        else:
            cells = _resize_nearest(self, tw, th)
        return Grid(tw, th, cells, group=self.group, brand=self.brand)

    def copy(self) -> "Grid":
        return Grid(self.width, self.height, [row[:] for row in self.cells],
                    group=self.group, brand=self.brand, meta=dict(self.meta))


# --------------------------------------------------------------------------
# 内部实现
# --------------------------------------------------------------------------

def _resize_nearest(grid: Grid, tw: int, th: int) -> list[list[str | None]]:
    out = []
    for y in range(th):
        sy = min(grid.height - 1, int(y * grid.height / th))
        row = []
        for x in range(tw):
            sx = min(grid.width - 1, int(x * grid.width / tw))
            row.append(grid.cells[sy][sx])
        out.append(row)
    return out


def _resize_area(grid: Grid, tw: int, th: int) -> list[list[str | None]]:
    out = []
    for y in range(th):
        y0 = int(y * grid.height / th)
        y1 = max(y0 + 1, int((y + 1) * grid.height / th))
        row = []
        for x in range(tw):
            x0 = int(x * grid.width / tw)
            x1 = max(x0 + 1, int((x + 1) * grid.width / tw))
            block = [
                grid.cells[yy][xx]
                for yy in range(y0, min(y1, grid.height))
                for xx in range(x0, min(x1, grid.width))
            ]
            filled = [c for c in block if c]
            row.append(Counter(filled).most_common(1)[0][0] if filled else None)
        out.append(row)
    return out


def _load_rgba(path: Path) -> np.ndarray:
    if not path.exists():
        raise FileNotFoundError(f"找不到图片: {path}")
    img = Image.open(path)
    return np.asarray(img.convert("RGBA")).astype(np.float32)


def _strip_background(arr: np.ndarray, bg: str, tol: int = 26) -> np.ndarray:
    """给不透明图片补一层 alpha：从四边泛洪去掉纯色底。"""
    h, w = arr.shape[:2]
    if bg == "none":
        return arr
    alpha = arr[..., 3]
    if alpha.min() < 250:  # 已有透明通道
        return arr
    if bg == "auto":
        corners = np.stack([arr[0, 0, :3], arr[0, -1, :3], arr[-1, 0, :3], arr[-1, -1, :3]])
        if np.ptp(corners, axis=0).max() > 12:  # 四角颜色不一致，不去底
            return arr
        key = corners.mean(0)
        if key.min() < 200:  # 底色偏深，不猜
            return arr
    elif bg == "white":
        key = np.array([255.0, 255.0, 255.0])
    else:
        raise ValueError(f"未知底色模式: {bg}")

    mask = np.abs(arr[..., :3] - key).max(-1) <= tol
    # 从四边泛洪，只去掉与边缘连通的底色区域
    from collections import deque

    seen = np.zeros((h, w), bool)
    dq = deque()
    for x in range(w):
        for y in (0, h - 1):
            if mask[y, x] and not seen[y, x]:
                seen[y, x] = True
                dq.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if mask[y, x] and not seen[y, x]:
                seen[y, x] = True
                dq.append((y, x))
    while dq:
        y, x = dq.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            yy, xx = y + dy, x + dx
            if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not seen[yy, xx]:
                seen[yy, xx] = True
                dq.append((yy, xx))
    out = arr.copy()
    out[seen, 3] = 0
    return out


def _fit_canvas(arr: np.ndarray, tw: int, th: int, fit: str) -> np.ndarray:
    """把图裁到内容后按目标尺寸摆放（输出 tw×th 的浮点 RGBA 画布）。"""
    alpha = arr[..., 3]
    ys, xs = np.where(alpha > 8)
    if len(xs) == 0:
        raise ValueError("图片全透明，没有可转换的内容")
    arr = arr[ys.min(): ys.max() + 1, xs.min(): xs.max() + 1]
    ch, cw = arr.shape[:2]

    canvas = np.zeros((th, tw, 4), np.float32)
    if fit == "stretch":
        img = Image.fromarray(arr.astype(np.uint8), "RGBA").resize((tw, th), Image.BOX)
        return np.asarray(img).astype(np.float32)
    if fit not in ("contain", "cover"):
        raise ValueError(f"未知贴合方式: {fit}")
    scale = min(tw / cw, th / ch) if fit == "contain" else max(tw / cw, th / ch)
    nw, nh = max(1, round(cw * scale)), max(1, round(ch * scale))
    img = Image.fromarray(arr.astype(np.uint8), "RGBA").resize((nw, nh), Image.BOX)
    small = np.asarray(img).astype(np.float32)
    ox, oy = (tw - nw) // 2, (th - nh) // 2
    sx0, sy0 = max(0, -ox), max(0, -oy)
    dx0, dy0 = max(0, ox), max(0, oy)
    copy_w = min(nw - sx0, tw - dx0)
    copy_h = min(nh - sy0, th - dy0)
    canvas[dy0: dy0 + copy_h, dx0: dx0 + copy_w] = small[sy0: sy0 + copy_h, sx0: sx0 + copy_w]
    return canvas


def _cells_from_canvas(canvas: np.ndarray, tw: int, th: int, alpha_threshold: float):
    """画布分辨率 ≥ 目标网格时，按格面积平均（画布可能更大，用最近邻重采样到 tw×th 会丢细节，
    所以这里对每个目标格取其在画布上的对应区域做加权平均）。"""
    ch, cw = canvas.shape[:2]
    rgb = canvas[..., :3]
    a = canvas[..., 3:4] / 255.0
    prem = rgb * a
    cells_rgb = np.zeros((th, tw, 3), np.float32)
    cells_a = np.zeros((th, tw), np.float32)
    for y in range(th):
        y0, y1 = int(y * ch / th), max(int(y * ch / th) + 1, int((y + 1) * ch / th))
        for x in range(tw):
            x0, x1 = int(x * cw / tw), max(int(x * cw / tw) + 1, int((x + 1) * cw / tw))
            block_a = a[y0:y1, x0:x1, 0]
            block_p = prem[y0:y1, x0:x1]
            cover = float(block_a.mean())
            cells_a[y, x] = cover
            if cover > 1e-3:
                cells_rgb[y, x] = block_p.reshape(-1, 3).mean(0) / block_a.mean()
    return cells_rgb, cells_a


def _kmeans(labs: np.ndarray, k: int, iters: int = 12) -> np.ndarray:
    """极简 k-means（Lab 空间），返回质心。"""
    if len(labs) <= k:
        return labs.copy()
    # 用最远点初始化，结果比随机稳
    centers = [labs[0]]
    for _ in range(1, k):
        d = np.min(np.linalg.norm(labs[:, None, :] - np.array(centers)[None, :, :], axis=2), axis=1)
        centers.append(labs[int(np.argmax(d))])
    centers = np.array(centers, dtype=np.float64)
    for _ in range(iters):
        dist = np.linalg.norm(labs[:, None, :] - centers[None, :, :], axis=2)
        assign = np.argmin(dist, axis=1)
        moved = False
        for i in range(k):
            members = labs[assign == i]
            if len(members):
                new = members.mean(0)
                if np.linalg.norm(new - centers[i]) > 1e-3:
                    moved = True
                centers[i] = new
        if not moved:
            break
    return centers


def _quantize_to_brand(cells_rgb, cells_a, brand_name: str, max_colors: int, threshold: float):
    b = palette.brand(brand_name)
    coords = np.argwhere(cells_a >= threshold)
    if len(coords) == 0:
        raise ValueError(f"没有一格的覆盖率 ≥ {threshold}，请调低 --alpha-threshold")

    labs = np.array([tuple(palette.rgb_to_lab(cells_rgb[y, x])) for y, x in coords])
    centers = _kmeans(labs, max(2, max_colors))

    # 每个簇找最近的可售豆色（排除透明/特殊系列）
    picked: list = []
    for center in centers:
        color, _ = b.nearest(tuple(palette.lab_to_rgb(center)), limit=1)[0]
        if color.code not in [c.code for c in picked]:
            picked.append(color)
    if not picked:
        picked = [b.nearest(tuple(cells_rgb[tuple(coords[0])]))[0][0]]

    # 每格归到已选豆色里最近的那个
    picked_labs = np.array([c.lab for c in picked])
    grid = [[None] * cells_a.shape[1] for _ in range(cells_a.shape[0])]
    for (y, x), lab in zip(coords, labs, strict=True):
        idx = int(np.argmin(np.linalg.norm(picked_labs - lab, axis=1)))
        grid[y][x] = picked[idx].code
    return grid


def _clean_isolated(grid: list[list[str | None]], rounds: int = 1):
    h, w = len(grid), len(grid[0])
    for _ in range(rounds):
        new = [row[:] for row in grid]
        for y in range(1, h - 1):
            for x in range(1, w - 1):
                code = grid[y][x]
                if not code:
                    continue
                neigh = [grid[y - 1][x], grid[y + 1][x], grid[y][x - 1], grid[y][x + 1]]
                if all(n != code for n in neigh):
                    filled = [n for n in neigh if n]
                    if filled:
                        new[y][x] = Counter(filled).most_common(1)[0][0]
        grid = new
    return grid


def _from_image(path: Path, size, *, brand, group, colors, fit, bg,
                alpha_threshold, clean) -> Grid:
    tw, th = align_size(size, group)
    arr = _load_rgba(path)
    arr = _strip_background(arr, bg)
    canvas = _fit_canvas(arr, tw, th, fit)
    cells_rgb, cells_a = _cells_from_canvas(canvas, tw, th, alpha_threshold)
    grid = _quantize_to_brand(cells_rgb, cells_a, brand, colors, alpha_threshold)
    if clean:
        grid = _clean_isolated(grid, 1)
    return Grid(tw, th, grid, group=group, brand=brand,
                meta={"source": str(path), "fit": fit, "colors": colors})
