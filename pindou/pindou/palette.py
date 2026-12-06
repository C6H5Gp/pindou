# -*- coding: utf-8 -*-
"""品牌色卡：加载、Lab 最近色、跨品牌对照。

色卡数据来源 https://github.com/HansBug/pindou-color-data （MIT），
已内置在 pindou/data/ 下，离线可用。
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

DATA_DIR = Path(__file__).with_name("data")

BRAND_FILES = {
    "MARD": "mard-291.json",
    "COCO": "coco-291.json",
    "漫漫": "manman-278.json",
    "盼盼": "panpan-289.json",
    "咪小窝": "mixiaowo-290.json",
}
BRANDS = tuple(BRAND_FILES)
DEFAULT_BRAND = "MARD"
# 只推荐常规单色系列：A–H 基本色 + M 莫兰迪；排除 P 珠光 / Q 温变 / R 果冻 / T 透明 / Y 夜光 / ZG 光变
SOLID_GROUPS = tuple("ABCDEFGHM")
# 透明/不可替代的豆子，不参与推荐
EXCLUDE = {"H1", "T1"}
# 用户实拍确认过的等价替换（白 H2 ↔ 奶白 H21）
PREFERRED_ALTS = {"H2": "H21"}

# 用户实拍标签确认过的官方对照（H21 那瓶），优先于自动计算
ALIASES = {
    "H21": {"COCO": "A11", "漫漫": "G1", "盼盼": "291", "咪小窝": "276"},
}


@dataclass(frozen=True)
class Color:
    code: str
    hex: str
    rgb: tuple[int, int, int]
    lab: tuple[float, float, float]
    group: str = ""


def rgb_to_lab(rgb) -> np.ndarray:
    arr = np.asarray(rgb, dtype=np.float64) / 255.0
    lin = np.where(arr <= 0.04045, arr / 12.92, ((arr + 0.055) / 1.055) ** 2.4)
    m = np.array(
        [
            [0.4124, 0.3576, 0.1805],
            [0.2126, 0.7152, 0.0722],
            [0.0193, 0.1192, 0.9505],
        ]
    )
    xyz = lin @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])


def lab_to_rgb(lab) -> tuple[int, int, int]:
    """Lab(D65) → sRGB（用于把聚类质心映射回颜色）。"""
    L, a, bb = lab
    fy = (L + 16) / 116
    fx = fy + a / 500
    fz = fy - bb / 200
    finv = lambda t: t ** 3 if t ** 3 > 0.008856 else (t - 16 / 116) / 7.787
    xyz = np.array([finv(fx), finv(fy), finv(fz)]) * np.array([0.95047, 1.0, 1.08883])
    m = np.array([[3.2406, -1.5372, -0.4986], [-0.9689, 1.8758, 0.0415], [0.0557, -0.2040, 1.0570]])
    rgb = xyz @ m.T
    rgb = np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * np.clip(rgb, 0, None) ** (1 / 2.4) - 0.055)
    return tuple(int(round(v * 255)) for v in np.clip(rgb, 0, 1))


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.strip().lstrip("#")
    if len(value) != 6:
        raise ValueError(f"非法颜色值: {value!r}")
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


def rgb_to_hex(rgb) -> str:
    return "#%02X%02X%02X" % tuple(int(round(c)) for c in rgb)


@lru_cache(maxsize=None)
def load_brand(brand: str) -> tuple[Color, ...]:
    """读取内置品牌色卡（带缓存）。"""
    if brand not in BRAND_FILES:
        raise KeyError(f"未知品牌 {brand!r}，可选: {', '.join(BRANDS)}")
    path = DATA_DIR / BRAND_FILES[brand]
    raw = json.loads(path.read_text(encoding="utf-8"))
    colors = []
    for item in raw["colors"]:
        rgb = tuple(item.get("rgb") or hex_to_rgb(item["hex"]))
        colors.append(
            Color(
                code=item["code"],
                hex=item["hex"].upper(),
                rgb=rgb,
                lab=tuple(float(v) for v in rgb_to_lab(rgb)),
                group=item.get("group", ""),
            )
        )
    if not colors:
        raise ValueError(f"{path} 中没有颜色数据")
    return tuple(colors)


class Brand:
    """单个品牌的色卡索引，提供最近色查询。"""

    def __init__(self, name: str):
        self.name = name
        self.colors = load_brand(name)
        self._by_code = {c.code: c for c in self.colors}
        self._labs = np.array([c.lab for c in self.colors])
        self._solid = [c for c in self.colors if c.group in SOLID_GROUPS] or list(self.colors)
        self._solid_labs = np.array([c.lab for c in self._solid])

    def __contains__(self, code: str) -> bool:
        return code in self._by_code

    def get(self, code: str) -> Color:
        try:
            return self._by_code[code]
        except KeyError:
            raise KeyError(f"{self.name} 没有色号 {code!r}") from None

    def nearest(self, rgb, limit: int = 1, solid_only: bool = True):
        """返回 [(Color, ΔE), ...]，按距离升序；默认只在该品牌的常规单色里找。"""
        lab = rgb_to_lab(rgb)
        colors, labs = (self._solid, self._solid_labs) if solid_only else (self.colors, self._labs)
        dist = np.linalg.norm(labs - lab, axis=1)
        order = [i for i in np.argsort(dist) if colors[i].code not in EXCLUDE][: max(1, limit)]
        return [(colors[i], float(dist[i])) for i in order]

    def alternatives(self, code: str, max_delta: float = 8.0):
        color = self.get(code)
        out = []
        preferred = PREFERRED_ALTS.get(code)
        if preferred and preferred in self:
            alt = self.get(preferred)
            out.append((alt, float(np.linalg.norm(np.array(alt.lab) - np.array(color.lab)))))
        for other, delta in self.nearest(color.rgb, limit=6):
            if other.code != code and delta <= max_delta and other.code != preferred:
                out.append((other, delta))
        return out


_registry: dict[str, Brand] = {}


def brand(name: str = DEFAULT_BRAND) -> Brand:
    if name not in _registry:
        _registry[name] = Brand(name)
    return _registry[name]


def cross_ref(code: str, base: str = DEFAULT_BRAND) -> dict[str, dict]:
    """把 base 品牌色号换算到其它品牌。

    返回 {品牌: {"code": 色号, "delta": ΔE, "approx": bool}}。
    ΔE 超过阈值时 approx=True（图上标 ~，表示只是近似，不保证同色）。
    """
    if code in ALIASES and base == DEFAULT_BRAND:
        return {
            b: {"code": c, "delta": 0.0, "approx": False}
            for b, c in ALIASES[code].items()
            if b != base
        }
    color = brand(base).get(code)
    result = {}
    for name in BRANDS:
        if name == base:
            continue
        match, delta = brand(name).nearest(color.rgb, limit=1)[0]
        if delta > 20:  # 差太多，不硬凑
            result[name] = {"code": "—", "delta": round(delta, 1), "approx": True}
        else:
            result[name] = {"code": match.code, "delta": round(delta, 1), "approx": delta > 12}
    return result
