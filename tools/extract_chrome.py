#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract_chrome.py — 从实机帧抄录地图屏的装饰 chrome(左水边 + 右面板镶边)。

背景
----
地图屏有两块与图块无关的装饰:

  * 左水边  x 0..31   × y 0..199   32×200 蓝/红/绿抖动条纹
  * 右面板  x 424..639 × y 0..199  216×200 镶嵌(EGA 抖动)边框 + 黑内区 + 红分隔线

两者的二进制来源**尚未定位**(已排除:MAPGRP 150 图块、DKAZARI 92 图块;
在 MAIN.EXE/MAIN.OVL/DAT 中按位图/索引序搜均无命中)。它们是 EGA 抖动图案
(绿+magenta / 白+灰 伪造中间色),很可能是 MAIN.EXE 里的程序化填充而非位图。

在定位到真实来源之前,本脚本从**已归档的实机帧** `docs/reference/real_map.png`
逐像素抄录 chrome,保证重制版画面可复现。面板内区的文字**留空**(由 js/font.js
按 `assets/data/map_panel.json` 的布局重绘),红分隔线保留。

产出
----
  assets/gfx/chrome_left.png    32×200
  assets/gfx/chrome_panel.png   216×200(内区文字已抹黑,红分隔线保留)
  assets/data/map_panel.json    面板几何(内框/红分隔线/文字行位)
"""
import os, sys, json
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'docs/reference/real_map.png')
OUT_GFX = os.path.join(ROOT, 'assets/gfx')
OUT_DATA = os.path.join(ROOT, 'assets/data')

BLACK = (0, 0, 0)
RED = (255, 85, 85)
WHITE = (255, 255, 255)
YELLOW = (255, 255, 85)

# ---- 面板几何(实机逐像素度量) ----
PANEL = dict(x=424, y=0, w=216, h=200)
INNER = dict(x=430, y=25, w=184, h=138)      # 内框:x430..613, y25..162
RED_LINES = [32, 75, 76, 119, 120, 163]      # 红分隔线 y(横跨 x430..613)
RED_X = (430, 613)


def main():
    im = Image.open(SRC).convert('RGB')
    os.makedirs(OUT_GFX, exist_ok=True)
    os.makedirs(OUT_DATA, exist_ok=True)

    # ---- 左水边 ----
    left = im.crop((0, 0, 32, 200))
    left.save(os.path.join(OUT_GFX, 'chrome_left.png'))

    # ---- 右面板:整块抄录,但把内区文字抹成黑(红分隔线保留) ----
    panel = im.crop((PANEL['x'], PANEL['y'], PANEL['x'] + PANEL['w'], PANEL['y'] + PANEL['h'])).copy()
    ix0, iy0 = INNER['x'] - PANEL['x'], INNER['y'] - PANEL['y']
    for y in range(iy0, iy0 + INNER['h']):
        for x in range(ix0, ix0 + INNER['w']):
            p = panel.getpixel((x, y))
            if p in (WHITE, YELLOW, (85, 255, 255)):
                panel.putpixel((x, y), BLACK)   # 文字像素抹黑,红/黑保留
    panel.save(os.path.join(OUT_GFX, 'chrome_panel.png'))

    geo = {
        'panel': PANEL,
        'inner': INNER,
        'red_lines_y': RED_LINES,
        'red_x': list(RED_X),
        'note': 'chrome 由 docs/reference/real_map.png 抄录;二进制源待逆向(EGA 抖动填充)',
    }
    with open(os.path.join(OUT_DATA, 'map_panel.json'), 'w') as f:
        json.dump(geo, f, ensure_ascii=False, indent=1)

    print('chrome_left.png  32x200')
    print('chrome_panel.png 216x200 (内区文字已抹黑)')
    print('map_panel.json   几何')


if __name__ == '__main__':
    main()
