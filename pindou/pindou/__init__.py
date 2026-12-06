# -*- coding: utf-8 -*-
"""拼豆图纸生成器：图片 / 网格预设 → 5×5 分组图纸、成品图、色号表。"""
from .grid import Grid, align_size, parse_size
from . import palette, render

__all__ = ["Grid", "align_size", "parse_size", "palette", "render"]
__version__ = "1.0.0"
