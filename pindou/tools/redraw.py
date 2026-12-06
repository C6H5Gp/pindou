# -*- coding: utf-8 -*-
"""重绘企鹅：16 色 MARD 调色板，带明暗分层。"""
from PIL import Image, ImageDraw
import numpy as np
from collections import Counter, deque

S = 6
N = 50
W = H = N

# 区域 id
BG, BODY, BELLY, FACE, HAT, BAND, BRIM, LENS, FRAME, BEAK, TIE, FOOT, CHIN = range(13)
COL = {BG:(0,0,0), BODY:(10,0,0), BELLY:(20,0,0), FACE:(30,0,0), HAT:(40,0,0),
       BAND:(50,0,0), BRIM:(60,0,0), LENS:(70,0,0), FRAME:(80,0,0), BEAK:(90,0,0),
       TIE:(100,0,0), FOOT:(110,0,0), CHIN:(120,0,0)}

img = Image.new('RGB', (W*S, H*S), COL[BG])
d = ImageDraw.Draw(img)

def B(x0,y0,x1,y1): return [x0*S, y0*S, x1*S, y1*S]
def ell(cx,cy,rx,ry,c): d.ellipse(B(cx-rx,cy-ry,cx+rx,cy+ry), fill=COL[c])
def poly(pts,c): d.polygon([(x*S,y*S) for x,y in pts], fill=COL[c])
def rect(x0,y0,x1,y1,c): d.rectangle(B(x0,y0,x1,y1), fill=COL[c])

# ---- 轮廓（按行，来自原图测量）----
L = [21,21,20,20,20,20,19,15,17,16,16,16,17,17,17,17,17,17,17,16,15,15,14,13,13,12,11,10,10,9,9,9,9,9,9,9,8,5,4,4,4,4,3,3,3,4,5,8,10,12]
R = [27,29,30,30,30,31,31,35,33,33,33,33,32,32,32,32,32,32,33,33,34,35,35,36,37,38,38,39,39,40,40,41,41,41,41,41,43,43,44,44,45,45,46,46,46,44,43,41,40,39]
arr = np.zeros((H*S, W*S, 3), np.uint8)
for y in range(H):
    arr[y*S:(y+1)*S, L[y]*S:(R[y]+1)*S] = COL[BODY]
silh = Image.fromarray(arr)
img.paste(silh, (0,0))

# ---- 白肚皮 ----
ell(25, 32.5, 10.8, 12.6, BELLY)
# ---- 脸 ----
ell(25, 15.0, 8.2, 6.4, FACE)
# ---- 下巴 ----
ell(25, 18.5, 4.6, 2.4, CHIN)
# ---- 帽冠 ----
poly([(21.5,6.6),(23,0.8),(27,0.8),(28.5,6.6)], HAT)
rect(19.6,6.0,30.4,7.0, HAT)
# 帽带
rect(20.0,4.6,30.0,6.0, BAND)
# 帽檐
ell(25, 8.0, 10.4, 2.0, BRIM)
# ---- 眼镜 ----
for x0,x1 in ((17.2,23.2),(25.8,31.8)):
    d.rounded_rectangle(B(x0,9.2,x1,13.0), radius=1.2*S, fill=COL[LENS])
    d.rounded_rectangle(B(x0-1.0,8.6,x1+1.0,13.6), radius=1.4*S, fill=COL[FRAME])
    d.rounded_rectangle(B(x0,9.2,x1,13.0), radius=1.2*S, fill=COL[LENS])
d.rectangle(B(23.2,10.0,25.8,11.8), fill=COL[FRAME])
# ---- 嘴 ----
poly([(21.5,13.2),(28.5,13.2),(31.6,16.8),(25,18.4),(18.4,16.8)], BEAK)
# 画在眼镜之上再压回眼镜下缘
d.rectangle(B(16,13.0,34,13.2), fill=COL[FRAME])
# ---- 领带 ----
poly([(23.6,17.4),(26.4,17.4),(27.4,20.0),(22.6,20.0)], TIE)
poly([(24.4,20.0),(25.6,20.0),(26.6,36.4),(25.0,39.2),(23.4,36.4)], TIE)
# ---- 脚 ----
for fx in (9.8, 40.2):
    ell(fx, 42.6, 7.4, 6.4, FOOT)

# ---- 降采样：众数 ----
a = np.asarray(img)
blk = a.reshape(H,S,W,S,3).transpose(0,2,1,3,4).reshape(H,W,S*S,3)
labels = np.zeros((H,W), np.int32)
keys = list(COL.items())
for y in range(H):
    for x in range(W):
        vals = blk[y,x]
        counts = Counter(map(tuple, vals))
        rgb = counts.most_common(1)[0][0]
        for lid, c in keys:
            if c == rgb:
                labels[y,x] = lid
                break

# ---- 边界层数（用于明暗）----
def layers(mask, n=3):
    dist = np.full(mask.shape, 99, np.float32)
    q = deque()
    for y in range(mask.shape[0]):
        for x in range(mask.shape[1]):
            if not mask[y,x]:
                dist[y,x] = 0
                q.append((y,x))
    while q:
        y,x = q.popleft()
        for dy,dx in ((1,0),(-1,0),(0,1),(0,-1)):
            yy,xx = y+dy, x+dx
            if 0<=yy<mask.shape[0] and 0<=xx<mask.shape[1] and dist[yy,xx] > dist[y,x]+1:
                dist[yy,xx] = dist[y,x]+1
                q.append((yy,xx))
    return dist

body = (labels == BODY)
belly = (labels == BELLY)
foot = (labels == FOOT)
beak = (labels == BEAK)
hat = (labels == HAT)
d_belly = layers(belly)
d_body = layers(body)

out = np.full((H,W), '.', dtype=object)
for y in range(H):
    for x in range(W):
        lid = labels[y,x]
        if lid == BG:
            continue
        c = None
        if lid == BODY:
            c = 'H7'
            if x >= 30 and d_body[y,x] <= 2: c = 'H16'
            if x <= 18 and d_body[y,x] == 1: c = 'H6'
        elif lid == BELLY:
            c = 'H2'
            if d_belly[y,x] == 1: c = 'H9'
            elif d_belly[y,x] == 2: c = 'H11'
        elif lid == FACE:
            c = 'H2'
        elif lid == CHIN:
            c = 'H9'
        elif lid == HAT:
            c = 'H7'
            if x <= 22 or (y <= 2 and 23 <= x <= 27): c = 'H6'
        elif lid == BAND:
            c = 'H5'
        elif lid == BRIM:
            c = 'H7'
            if y >= 9: c = 'H16'
            elif x <= 17 or x >= 33: c = 'H6'
        elif lid == LENS:
            c = 'H7'
        elif lid == FRAME:
            c = 'H4'
        elif lid == BEAK:
            if y <= 14: c = 'A20'
            elif y <= 16: c = 'G5'
            elif y == 17: c = 'G10'
            else: c = 'F10'
        elif lid == TIE:
            c = 'H7'
            if x == 24 and y >= 21: c = 'H16'
        elif lid == FOOT:
            if y <= 38: c = 'A20'
            elif y <= 44: c = 'G5'
            elif y <= 46: c = 'G10'
            else: c = 'F10'
        out[y,x] = c

# 眼镜高光
for (yy, x0, x1) in ((10, 19, 21), (10, 28, 30), (11, 19, 20), (11, 28, 29)):
    for x in range(x0, x1+1):
        if out[yy,x] == 'H7': out[yy,x] = 'H2'

lines = ["# size=50x50 group=5 codes=MARD"]
for y in range(H):
    lines.append(' '.join(out[y]))
open('presets/penguin_50_v2.txt','w').write('\n'.join(lines)+'\n')
print('written')
