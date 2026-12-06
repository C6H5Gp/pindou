# -*- coding: utf-8 -*-
"""极简 SVG path 光栅化：只处理 M/L/H/V/C/Z（够画 Arch 标志）。"""
import re, sys
import numpy as np
from PIL import Image, ImageDraw

NUMS = re.compile(r'[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?')
CMDS = set('MmLlHhVvCcAaZz')

def parse(d):
    tokens = re.findall(r'[MmLlHhVvCcAaZz]|[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?', d)
    subs, cur = [], []
    x = y = sx = sy = 0.0
    i, cmd = 0, None

    def is_cmd(k):
        return i + k < len(tokens) and tokens[i + k] in CMDS

    while i < len(tokens):
        t = tokens[i]
        if t in CMDS:
            cmd = t
            i += 1
            if cmd in 'Zz':
                if cur:
                    cur.append((sx, sy)); subs.append(cur); cur = []
                continue
            if cmd in 'Mm':
                # 先读一对坐标开新子路径
                px, py = float(tokens[i]), float(tokens[i + 1]); i += 2
                if cur: subs.append(cur)
                if cmd == 'm':
                    px, py = x + px, y + py
                cur = [(px, py)]
                x, y = sx, sy = px, py
                cmd = 'L' if cmd == 'M' else 'l'
                continue
            continue
        if is_cmd(0):
            continue
        if cmd in 'Ll':
            px, py = float(tokens[i]), float(tokens[i + 1]); i += 2
            if cmd == 'l': px, py = x + px, y + py
            x, y = px, py; cur.append((x, y))
        elif cmd in 'Hh':
            px = float(tokens[i]); i += 1
            x = px if cmd == 'H' else x + px
            cur.append((x, y))
        elif cmd in 'Vv':
            py = float(tokens[i]); i += 1
            y = py if cmd == 'V' else y + py
            cur.append((x, y))
        elif cmd in 'Aa':
            # 圆弧：仅按终点连线近似（标志里弧度很小，50px 下无差别）
            nums = []
            while i < len(tokens) and tokens[i] not in CMDS:
                nums.append(float(tokens[i])); i += 1
            px, py = nums[-2], nums[-1]
            if cmd == 'a': px, py = x + px, y + py
            x, y = px, py; cur.append((x, y))
        elif cmd in 'Cc':
            vals = [float(tokens[i + k]) for k in range(6)]; i += 6
            if cmd == 'c':
                vals = [x + vals[0], y + vals[1], x + vals[2], y + vals[3], x + vals[4], y + vals[5]]
            P0 = (x, y)
            for s in range(1, 25):
                t_ = s / 24; mt = 1 - t_
                bx = mt**3*P0[0] + 3*mt*mt*t_*vals[0] + 3*mt*t_*t_*vals[2] + t_**3*vals[4]
                by = mt**3*P0[1] + 3*mt*mt*t_*vals[1] + 3*mt*t_*t_*vals[3] + t_**3*vals[5]
                cur.append((bx, by))
            x, y = vals[4], vals[5]
        else:
            i += 1
    if cur: subs.append(cur)
    return subs


def render(svg_path, out_png, size=512, color=(23,147,209)):
    d = re.search(r'\sd="([^"]+)"', open(svg_path).read()).group(1)
    subs = parse(d)
    mask = Image.new('L', (size, size), 0)
    for pts in subs:
        m = Image.new('L', (size, size), 0)
        ImageDraw.Draw(m).polygon([(p[0]/24*size, p[1]/24*size) for p in pts], fill=255)
        mask = Image.fromarray(np.bitwise_xor(np.asarray(mask), np.asarray(m)))
    img = Image.new('RGBA', (size, size), color + (0,))
    img.putalpha(mask)
    img.save(out_png)

if __name__ == '__main__':
    render(sys.argv[1], sys.argv[2])
    print('ok')
