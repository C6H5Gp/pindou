# -*- coding: utf-8 -*-
"""在定稿网格上做明暗分层：更多颜色，但不制造噪点。"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pindou.grid import Grid

g = Grid.from_text("presets/penguin_50.txt")
c = [row[:] for row in g.cells]
W, H = g.width, g.height

def code(x, y):
    if 0 <= x < W and 0 <= y < H:
        return c[y][x]
    return None

# 1) 帽带 → 更亮的灰
for y in (4, 5):
    for x in range(W):
        if c[y][x] == 'H6':
            c[y][x] = 'H5'

# 2) 帽冠左缘高光（每行最左一格）
for y in range(0, 7):
    xs = [x for x in range(W) if c[y][x]]
    if xs:
        x = min(xs)
        if c[y][x] == 'H7':
            c[y][x] = 'H6'

# 3) 帽檐两端压暗
for x in list(range(15, 18)) + list(range(33, 36)):
    if c[7][x] == 'H7':
        c[7][x] = 'H6'

# 4) 镜框：下沿用浅灰，侧框保持中灰
for x in range(17, 33):
    if c[12][x] == 'H4':
        c[12][x] = 'H3'

# 5) 肚皮右缘 1px 阴影
for y in range(H):
    for x in range(W - 1):
        if c[y][x] == 'H2' and c[y][x + 1] == 'H7':
            c[y][x] = 'H9'

# 6) 下巴（嘴下方）加一点暖灰
for y in (18, 19):
    for x in range(W):
        if c[y][x] == 'H2' and code(x, y - 1) in ('F10', 'G10'):
            c[y][x] = 'H11'

# 7) 身体：左缘环境光 H6、右缘暗部 H16
for y in range(H):
    xs = [x for x in range(W) if c[y][x]]
    if not xs:
        continue
    lx, rx = min(xs), max(xs)
    if c[y][lx] == 'H7' and lx + 1 < W and c[y][lx + 1] == 'H7':
        c[y][lx] = 'H6'
    if c[y][rx] == 'H7' and rx - 1 >= 0 and c[y][rx - 1] == 'H7':
        c[y][rx] = 'H16'

# 8) 领带左缘高光
for y in range(21, 39):
    if c[y][24] == 'H7':
        c[y][24] = 'H16'

out = Grid(W, H, c, group=g.group, brand=g.brand)
out.save("presets/penguin_50_v3.txt")
print("ok", out.counts())
