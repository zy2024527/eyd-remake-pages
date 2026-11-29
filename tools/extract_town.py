#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract_town.py — 城镇屏(town_menu)抄录提取器

输入:assets/refs/town_menu.png(实机 640×200 参考帧)
输出:
  assets/gfx/town_chrome.png      静态底图(边框/框体/面板;文字与精灵区抹成底色)
  assets/gfx/town/portrait.png    NPC 立绘(动态;待换 KAOGRP/CHARAGRP)
  assets/gfx/town/item_icon.png   客棧内窗道具图标(动态)
  assets/gfx/town/cursor.png      白箭头光标精灵
  assets/data/town_screen.json    绘制 op 列表(文字逐字坐标/颜色 + 精灵)

方法(7b fit_panel 思路的通用化):
  字模掩码哈希反查 —— atlas 16×11(CJK)+ MAIN.EXE 0x4FBB0 8×11(ASCII)建
  mask→char 反查表,对全屏滑窗精确匹配;黑底反显(黄条上的「姓名」)按
  黑前景单独扫。匹配到的字形坐标即 op;chrome 把 op 覆盖区抹成该格主色。
  最终 assert:chrome + 回放 == 参考帧(逐像素),差一处即报错。
"""
import json
import os
import unicodedata
from collections import Counter

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF = os.path.join(ROOT, 'assets/refs/town_menu.png')
ATLAS = os.path.join(ROOT, 'assets/gfx/font/atlas.png')
ATLAS_IDX = os.path.join(ROOT, 'assets/gfx/font/index.json')
ASCII11 = os.path.join(ROOT, 'assets/gfx/font/ascii11.json')

OUT_CHROME = os.path.join(ROOT, 'assets/gfx/town_chrome.png')
OUT_SPR = os.path.join(ROOT, 'assets/gfx/town')
OUT_JSON = os.path.join(ROOT, 'assets/data/town_screen.json')

W, H = 640, 200
COLS = 64
COLORS = {
    'black': (0, 0, 0), 'white': (255, 255, 255), 'blue': (85, 85, 255),
    'red': (255, 85, 85), 'yellow': (255, 255, 85), 'green': (85, 255, 85),
    'magenta': (255, 85, 255), 'cyan': (85, 255, 255),
}

# 精灵窗口(内含精确 bbox 自动收紧)
SPRITES = [
    ('portrait',   (144, 21, 188, 50), 'blue'),    # NPC 立绘(动态)
    ('item_icon',  (62, 38, 109, 65), 'blue'),     # 客棧内窗图标(动态)
    ('cursor',     (310, 92, 340, 122), 'black'),  # 光标箭头(动态)
]

# 反显字形扫描区(黄条黑字「姓名」)
INVERT_SCAN = (185, 92, 248, 110)   # x0,y0,x1,y1

# 文本带(严格避开抖动边框/白线,防稀疏字形掩码假匹配)
SCAN_REGIONS = [
    (44, 18, 116, 36),    # 客棧
    (200, 22, 344, 42),   # 对话行
    (130, 52, 204, 70),   # 友好行
    (44, 90, 104, 153),   # 命令框1
    (108, 94, 170, 157),  # 命令框2
    (186, 94, 250, 157),  # 命令框3(含反显表头)
    (442, 15, 622, 29),   # 面板 date
    (442, 33, 622, 46),   # 面板 names
    (442, 47, 622, 60),   # 面板 stat1
    (442, 61, 622, 74),   # 面板 stat2
    (442, 167, 622, 180), # 面板 gold
]


def _is_junk(ch):
    """制表符/块元素/各种横竖线——不是文本,禁止参与匹配(黄条边缘会假命中)"""
    n = unicodedata.name(ch, '')
    return any(k in n for k in ('BLOCK', 'BOX DRAWINGS', 'DASH',
                                'LOW LINE', 'MINUS', 'BAR', 'LINE'))


def load_masks():
    """mask(bytes, 1=前景) → [char,...] 反查表:CJK 16×11 + ASCII 8×11"""
    atlas = np.array(Image.open(ATLAS).convert('RGB'))
    idx = json.load(open(ATLAS_IDX))
    amap = idx['map'] if 'map' in idx else idx
    cjk = {}
    for ch, i in amap.items():
        i = int(i)
        r, c = divmod(i, COLS)
        sub = atlas[r * 11:r * 11 + 11, c * 16:c * 16 + 16]
        key = bytes(np.all(sub == 255, axis=2).astype(np.uint8).flatten())
        if _is_junk(ch):
            continue
        cjk.setdefault(key, []).append(ch)

    a11 = json.load(open(ASCII11))
    gl = a11['glyphs'] if 'glyphs' in a11 else a11
    asc = {}
    for k, rows in gl.items():
        # 键 = 码位十进制字符串;rows: 11 行 u8(MSB-first)
        ch = chr(int(k)) if k.isdigit() else k
        m = np.zeros((11, 8), bool)
        for y, v in enumerate(rows if isinstance(rows, list) else [rows]):
            v = int(v, 16) if isinstance(v, str) else int(v)
            for x in range(8):
                if v & (0x80 >> x):
                    m[y, x] = True
        asc.setdefault(bytes(m.astype(np.uint8).flatten()), []).append(ch)
    return cjk, asc


def scan(img, fg, masks, w, h, region=None):
    """滑窗精确匹配,返回 op 列表 [(x,y,char)]"""
    x0, y0 = 0, 0
    x1, y1 = W, H
    if region:
        x0, y0, x1, y1 = region
    ink = np.all(img == np.array(fg), axis=2)
    hits = []
    for y in range(y0, y1 - h + 1):
        for x in range(x0, x1 - w + 1):
            win = ink[y:y + h, x:x + w]
            if not win.any():
                continue
            key = bytes(win.astype(np.uint8).flatten())
            if key in masks:
                hits.append((x, y, masks[key][0]))
    return hits


def dominant_bg(img, x, y, w, h, fg):
    """格内背景色 = 除前景外的主色(密笔画字的前景可能占多数,不能直接取主色)"""
    reg = [tuple(p) for p in img[y:y + h, x:x + w].reshape(-1, 3)]
    cnt = Counter(reg)
    cnt.pop(tuple(fg), None)
    if not cnt:          # 整格都是前景(实心块)
        return tuple(int(v) for v in fg)
    return cnt.most_common(1)[0][0]


def main():
    img = np.array(Image.open(REF).convert('RGB'))
    cjk_masks, asc_masks = load_masks()

    ops = []
    # ---- 文字扫描:白/黄前景;黑仅反显区(黄条黑字「姓名」) ----
    for cname in ('white', 'yellow'):
        col = COLORS[cname]
        for region in SCAN_REGIONS:
            for x, y, ch in scan(img, col, cjk_masks, 16, 11, region):
                ops.append({'t': 'cjk', 'x': x, 'y': y, 'ch': ch, 'color': cname})
            for x, y, ch in scan(img, col, asc_masks, 8, 11, region):
                ops.append({'t': 'ascii', 'x': x, 'y': y, 'ch': ch, 'color': cname})
    for x, y, ch in scan(img, COLORS['black'], cjk_masks, 16, 11, INVERT_SCAN):
        ops.append({'t': 'cjk', 'x': x, 'y': y, 'ch': ch, 'color': 'black'})

    # ---- 去重/去重叠:ASCII 窗口与任一 CJK 格重叠即弃(防子图案假匹配) ----
    cjk_cells = [(o['x'], o['y']) for o in ops if o['t'] == 'cjk']
    def overlaps_cjk(o):
        if o['t'] != 'ascii':
            return False
        for cx, cy in cjk_cells:
            if (o['x'] < cx + 16 and cx < o['x'] + 8 and
                    o['y'] < cy + 11 and cy < o['y'] + 11):
                return True
        return False
    seen = set()
    uniq = []
    for o in ops:
        k = (o['t'], o['x'], o['y'], o['ch'], o['color'])
        if k in seen or overlaps_cjk(o):
            continue
        seen.add(k)
        uniq.append(o)
    ops = uniq

    # ---- 精灵 ----
    sprites = []
    for name, (ax0, ay0, ax1, ay1), bg in SPRITES:
        reg = img[ay0:ay1, ax0:ax1]
        m = ~np.all(reg == np.array(COLORS[bg]), axis=2)
        ys, xs = np.where(m)
        bx0, by0 = ax0 + int(xs.min()), ay0 + int(ys.min())
        bx1, by1 = ax0 + int(xs.max()) + 1, ay0 + int(ys.max()) + 1
        spr = Image.fromarray(img[by0:by1, bx0:bx1].copy())
        os.makedirs(OUT_SPR, exist_ok=True)
        spr.save(os.path.join(OUT_SPR, name + '.png'))
        sprites.append({'t': 'img', 'src': 'gfx/town/%s.png' % name,
                        'x': bx0, 'y': by0, 'w': bx1 - bx0, 'h': by1 - by0})

    # ---- chrome:抹掉 op 覆盖区(填该格主色) ----
    chrome = img.copy()
    def erase(x, y, w, h, fg):
        c = dominant_bg(img, x, y, w, h, fg)
        chrome[y:y + h, x:x + w] = c
    for o in ops:
        fg = COLORS[o['color']]
        erase(o['x'], o['y'], 16, 11, fg) if o['t'] == 'cjk' else erase(o['x'], o['y'], 8, 11, fg)
    for s in sprites:
        erase(s['x'], s['y'], s['w'], s['h'], (1, 2, 3))
    Image.fromarray(chrome).save(OUT_CHROME)

    # ---- 自证:chrome + 回放 == 参考帧 ----
    out = chrome.copy()
    a11rows = {chr(int(k)): v for k, v in
               (json.load(open(ASCII11)).get('glyphs') or {}).items()}
    atlas = np.array(Image.open(ATLAS).convert('RGB'))
    idx = json.load(open(ATLAS_IDX))
    amap = idx['map'] if 'map' in idx else idx
    for o in ops:
        c = COLORS[o['color']]
        if o['t'] == 'cjk':
            i = int(amap[o['ch']]); r, cc = divmod(i, COLS)
            sub = np.all(atlas[r * 11:r * 11 + 11, cc * 16:cc * 16 + 16] == 255, axis=2)
            for yy in range(11):
                for xx in range(16):
                    if sub[yy, xx]:
                        out[o['y'] + yy, o['x'] + xx] = c
        else:
            rows = a11rows[o['ch']]
            for yy in range(11):
                v = rows[yy]
                for xx in range(8):
                    if v & (0x80 >> xx):
                        out[o['y'] + yy, o['x'] + xx] = c
    for s in sprites:
        sp = np.array(Image.open(os.path.join(ROOT, 'assets', s['src'])))
        out[s['y']:s['y'] + s['h'], s['x']:s['x'] + s['w']] = sp
    diff = int((np.abs(out.astype(int) - img.astype(int)).sum(2) > 0).sum())
    if diff:
        dm = (np.abs(out.astype(int) - img.astype(int)).sum(2) > 0)
        Image.fromarray((dm * 255).astype(np.uint8)).save('/tmp/eydrun/town_diff.png')
        ys, xs = np.where(dm)
        for y in sorted(set(ys.tolist())):
            r = xs[ys == y]
            print('  diff y%d n=%d x%d..%d' % (y, len(r), r.min(), r.max()))
    assert diff == 0, 'chrome+回放 与参考帧不一致: %d px' % diff

    doc = {
        'source': 'assets/refs/town_menu.png (DOSBox-X 实机帧逐像素抄录)',
        'note': 'portrait/item_icon/cursor 为动态内容,当前自参考帧裁出,'
                '待 KAOGRP/CHARAGRP 解出后换数据源',
        'ops': ops,
        'sprites': sprites,
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    json.dump(doc, open(OUT_JSON, 'w'), ensure_ascii=False, indent=1)
    print('ops: %d (cjk %d ascii %d), sprites: %d' % (
        len(ops), sum(1 for o in ops if o['t'] == 'cjk'),
        sum(1 for o in ops if o['t'] == 'ascii'), len(sprites)))
    for s in sprites:
        print('  sprite', s['src'], s['x'], s['y'], s['w'], s['h'])
    print('chrome+回放 diff = 0 ✓')


if __name__ == '__main__':
    main()
