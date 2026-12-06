# -*- coding: utf-8 -*-
"""重画头部（帽子更立体、眼镜更大、嘴更圆），身体沿用 v3 的分层。"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pindou.grid import Grid

g = Grid.from_text("presets/penguin_50_v3.txt")
c = [row[:] for row in g.cells]
W, H = g.width, g.height

def put(y, x0, s):
    for i, tok in enumerate(s.split()):
        c[y][x0 + i] = tok

def clear(y):
    for x in range(W):
        c[y][x] = None

for y in range(0, 20):
    clear(y)

# 帽冠（带一点收腰）
head = {
 0:  (23, "H7 H7 H7 H7 H7"),
 1:  (22, "H7 H7 H7 H7 H7 H7 H7"),
 2:  (21, "H7 H7 H7 H7 H7 H7 H7 H7 H7"),
 3:  (20, "H7 H7 H7 H7 H7 H7 H7 H7 H7 H7 H7"),
 4:  (19, "H5 H5 H5 H5 H5 H5 H5 H5 H5 H5 H5 H5 H5"),
 5:  (19, "H5 H5 H5 H5 H5 H5 H5 H5 H5 H5 H5 H5 H5"),
 6:  (16, "H7 H7 H7 H7 H7 H7 H7 H7 H7 H7 H7 H7 H7 H7 H7 H7 H7 H7 H7"),
 7:  (15, "H6 H6 " + "H7 "*17 + "H6 H6"),
 # 眼镜
 8:  (17, "H4 H4 H4 H4 H4 H4 H4 H4 H4 H4 H4 H4 H4 H4 H4 H4"),
 9:  (17, "H4 " + "H7 H7 H7 H7 H7 H7 " + "H4 H4 " + "H7 H7 H7 H7 H7 H7 " + "H4"),
 10: (17, "H4 " + "H7 H2 H2 H7 H7 H7 " + "H4 H4 " + "H7 H7 H2 H2 H2 H7 " + "H4"),
 11: (17, "H4 " + "H7 H2 H7 H7 H7 H7 " + "H4 H4 " + "H7 H7 H2 H2 H7 H7 " + "H4"),
 12: (17, "H3 H3 H3 H3 H3 H3 H3 H3 H3 H3 H3 H3 H3 H3 H3 H3"),
 # 嘴
 13: (20, "H2 G5 G5 G5 G5 G5 G5 G5 G5 G5 H2"),
 14: (19, "H2 G5 A20 A20 A20 A20 A20 A20 A20 A20 G5 H2"),
 15: (18, "H2 G5 A20 A20 A20 A20 A20 A20 A20 A20 A20 G5 H2"),
 16: (18, "H2 G5 G5 G5 G5 G5 G5 G5 G5 G5 G5 G5 G5 H2"),
 17: (19, "H2 G10 G10 G10 G10 G10 G10 G10 G10 G10 G10 H2"),
 18: (20, "H2 H2 F10 F10 F10 F10 F10 F10 H2 H2"),
 19: (17, "H2 H2 H2 H2 H2 H2 H2 H2 H2 H2 H2 H2 H2 H2 H2"),
}
for y, (x0, s) in head.items():
    put(y, x0, s)

# 领带结从下巴下面开始
for y in range(19, 22):
    put(y, 23, "H7 H7 H7 H7")

out = Grid(W, H, c, group=g.group, brand=g.brand)
out.save("presets/penguin_50_v4.txt")
print("ok")
