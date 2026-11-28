#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""STDCP12.PAT 字模 → assets/gfx/font/{atlas.png, index.json}

格式(docs/formats-findings.md §2.1):13736 字模 × 22B = 11 行 × u16 BE 位图(16×11 px)。
槽位序:text_lib.SEQ(符号 408 + 间隙 276 + L1 5402 + L2 7652)。

atlas.png  : 64 列 × 215 行单元格(16×11),白色透明前景(用 CSS/canvas 着色)
index.json : {cell_w, cell_h, cols, count, map: {"字": cellIdx, ...}}
             (未知字模(□)不出现在 map,但 cell 仍可按 index 直接取)

用法: python3 extract_font.py [游戏目录] [assets 目录]
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import text_lib as T

GAME = sys.argv[1] if len(sys.argv) > 1 else '/home/zy/game/eyd'
ASSETS = sys.argv[2] if len(sys.argv) > 2 else \
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets')
OUT = os.path.join(ASSETS, 'gfx', 'font')
os.makedirs(OUT, exist_ok=True)

CW, CH, COLS = 16, 11, 64
d = open(os.path.join(GAME, 'STDCP12.PAT'), 'rb').read()
N = len(d) // 22
assert N == 13736, N
rows = (N + COLS - 1) // COLS

from PIL import Image
atlas = Image.new('RGBA', (COLS * CW, rows * CH), (0, 0, 0, 0))
ap = atlas.load()
for i in range(N):
    g = d[i*22:(i+1)*22]
    ox, oy = (i % COLS) * CW, (i // COLS) * CH
    for r in range(11):
        bits = (g[r*2] << 8) | g[r*2 + 1]
        for c in range(16):
            if bits >> (15 - c) & 1:
                ap[ox + c, oy + r] = (255, 255, 255, 255)
atlas.save(os.path.join(OUT, 'atlas.png'))

mp = {}
for i, ch in enumerate(T.SEQ[:N]):
    if ch and ch != '\u25a1':
        mp.setdefault(ch, i)
obj = {'source': 'STDCP12.PAT', 'glyph_count': N,
       'cell_w': CW, 'cell_h': CH, 'cols': COLS,
       'note': '16×11 u16 BE 位图;map 为 字符→cell 序号(atlas 64 列)', 'map': mp}
with open(os.path.join(OUT, 'index.json'), 'w', encoding='utf-8') as f:
    json.dump(obj, f, ensure_ascii=False, separators=(',', ':'))
print('atlas: %dx%d px, %d 字模;index: %d 字符' % (atlas.size[0], atlas.size[1], N, len(mp)))
