#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
extract_save.py — 存档屏(实机帧 assets/refs/save_dialog.png)抄录建模

存档屏是叠在城镇屏上的对话框(第 8 步,docs/step8-exploration.md):
  * 对话行「儲存在何處？」、立绘换人、友好行清空;
  * 框2 区被黑清空,大存档框 x185..390:「儲存」+ 3 槽「空檔案」+「中斷」;
  * 高亮槽 = 黄条(黑字),白箭头光标压在条上 → 二者建模为**动态元素**:
    chrome 里黄条位置存"未选中态"(纯蓝),JS 按 sel 画黄条+改字色+移光标。

产物:
  assets/gfx/save_chrome.png    静态底图(动态区已抹)
  assets/gfx/save/portrait.png  NPC 立绘(矩形裁剪)
  assets/gfx/save/item_icon.png 道具图标(同城镇帧,独立一份便于各自演进)
  assets/gfx/save/cursor.png    白箭头光标(仅白像素,RGBA 透明底)
  assets/data/save_screen.json  {selbar, ops(row 标注), sprites}

自证:chrome + 动态回放(sel=0) == 参考帧,逐像素 0 diff 才落盘。
"""
import json
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract_town as T  # noqa: E402  复用 load_masks/scan/dominant_bg

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF = os.path.join(ROOT, 'assets/refs/save_dialog.png')
CHROME = os.path.join(ROOT, 'assets/gfx/save_chrome.png')
SPRDIR = os.path.join(ROOT, 'assets/gfx/save')
OUT_JSON = os.path.join(ROOT, 'assets/data/save_screen.json')

# 文本带(严格避开抖动边框/白色虚线;方法教训见 extract_town.py)
SCAN_REGIONS = [
    (44, 18, 116, 36),    # 客棧
    (200, 22, 344, 42),   # 对话行 儲存在何處？
    (44, 90, 100, 153),   # 命令框1 住宿/會面/存檔/分別/離開
    (192, 78, 240, 92),   # 存档框标题 儲存
    (200, 94, 320, 144),  # 槽列表(空檔案×3 + 中斷)
    (442, 15, 622, 29),   # 面板 date
    (442, 33, 622, 46),   # 面板 names
    (442, 47, 622, 60),   # 面板 stat1
    (442, 61, 622, 74),   # 面板 stat2
    (442, 167, 622, 180), # 面板 gold
]
INVERT_REGION = (200, 94, 320, 108)   # 黑字反显(黄条上的「空檔案」)

# 精灵窗口:(名字, (x0,y0,x1,y1), mode)  rect=整矩形贴图; mask=仅白像素透明底
SPRITES = [
    ('portrait',  (144, 21, 188, 50),  'rect'),
    ('item_icon', (62, 38, 109, 65),   'rect'),
    ('cursor',    (315, 96, 337, 118), 'mask'),
]

COLORS = T.COLORS
ROW_Y0, ROW_PITCH, ROWS = 96, 12, 4   # 槽行:0..2=空檔案,3=中斷


def measure_selbar(img):
    """高亮黄条 = 每行黄色最长连跑的 bbox(排除右端静态装饰虚线)"""
    yellow = np.all(img == COLORS['yellow'], axis=2)
    ys0, ys1 = 10**9, -1
    xs0 = 10**9
    for y in range(88, 114):
        row = yellow[y, 195:400]
        runs = []
        s = None
        for i, v in enumerate(row):
            if v and s is None:
                s = i
            elif not v and s is not None:
                runs.append((s, i - 1))
                s = None
        if s is not None:
            runs.append((s, len(row) - 1))
        runs = [r for r in runs if r[1] - r[0] + 1 >= 4]   # 剔除交替虚线的 1px 连跑
        if sum(r[1] - r[0] + 1 for r in runs) > 100:
            ys0, ys1 = min(ys0, y), max(ys1, y)
            xs0 = min(xs0, 195 + runs[0][0])
    # 右缘 = 全部条行均为黄的最后一列(384 列奇偶交替虚线不算实心段)
    xs1 = max(c for c in range(300, 400) if all(yellow[y, c] for y in range(ys0, ys1 + 1)))
    return {'x': int(xs0), 'y': int(ys0), 'w': int(xs1 - xs0 + 1), 'h': int(ys1 - ys0 + 1)}


def tighten_rect(img, x0, y0, x1, y1, bg):
    """矩形精灵:按"非背景色"收紧 bbox(四边裁掉纯背景行列)"""
    sub = img[y0:y1, x0:x1]
    nz = np.any(sub != np.array(bg, np.uint8), axis=2)
    ys, xs = np.where(nz)
    return (x0 + int(xs.min()), y0 + int(ys.min()),
            int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1))


def main():
    img = np.array(Image.open(REF).convert('RGB'))
    cjk, asc = T.load_masks()
    rev = {ch: k for k, v in cjk.items() for ch in v}   # 字符 → 掩码(16×11)
    rev_a = {ch: k for k, v in asc.items() for ch in v}  # 字符 → 掩码(8×11)

    bar = measure_selbar(img)
    assert bar == {'x': 216, 'y': 96, 'w': 168, 'h': 12}, 'selbar 几何变了: %s' % bar
    print('selbar', bar)

    sprite_rects = [(x0, y0, x1, y1) for _, (x0, y0, x1, y1), _ in SPRITES]

    def in_sprite(x, y, w, h):
        return any(x < x1 and x0 < x + w and y < y1 and y0 < y + h
                   for x0, y0, x1, y1 in sprite_rects)

    # ---- 文字扫描 ----
    ops = []
    for cname in ('white', 'yellow'):
        col = COLORS[cname]
        for region in SCAN_REGIONS:
            for x, y, ch in T.scan(img, col, cjk, 16, 11, region):
                if not in_sprite(x, y, 16, 11):
                    ops.append({'t': 'cjk', 'x': x, 'y': y, 'ch': ch, 'color': cname})
            for x, y, ch in T.scan(img, col, asc, 8, 11, region):
                if not in_sprite(x, y, 8, 11):
                    ops.append({'t': 'ascii', 'x': x, 'y': y, 'ch': ch, 'color': cname})
    for x, y, ch in T.scan(img, COLORS['black'], cjk, 16, 11, INVERT_REGION):
        if not in_sprite(x, y, 16, 11):
            ops.append({'t': 'cjk', 'x': x, 'y': y, 'ch': ch, 'color': 'black'})

    # ASCII 与任一 CJK 格重叠即弃;CJK 彼此重叠只留第一个(防子图案假匹配)
    cjk_cells = [(o['x'], o['y']) for o in ops if o['t'] == 'cjk']
    keep, seen_cjk = [], set()
    for o in ops:
        if o['t'] == 'ascii' and any(
                o['x'] < cx + 16 and cx < o['x'] + 8 and
                o['y'] < cy + 11 and cy < o['y'] + 11 for cx, cy in cjk_cells):
            continue
        if o['t'] == 'cjk':
            if (o['x'], o['y']) in seen_cjk:
                continue
            seen_cjk.add((o['x'], o['y']))
        keep.append(o)
    ops = keep

    # 槽行标注(JS 依 sel 切换 黑/白)
    for o in ops:
        if 200 <= o['x'] <= 320 and o['y'] in (ROW_Y0 + i * ROW_PITCH for i in range(ROWS)):
            o['row'] = (o['y'] - ROW_Y0) // ROW_PITCH

    # ---- 精灵 ----
    sprites = []
    os.makedirs(SPRDIR, exist_ok=True)
    for name, (x0, y0, x1, y1), mode in SPRITES:
        if mode == 'rect':
            sx, sy, w, h = tighten_rect(img, x0, y0, x1, y1, COLORS['blue'])
            crop = Image.fromarray(img[sy:sy + h, sx:sx + w])
        else:   # mask:白填充+黑描边,形状内蓝/黄空洞保持透明
            sub = img[y0:y1, x0:x1]
            white = np.all(sub >= 240, axis=2)
            black = np.all(sub == 0, axis=2)
            keepm = white | black
            ys, xs = np.where(keepm)
            sx, sy = x0 + int(xs.min()), y0 + int(ys.min())
            w, h = int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)
            rgba = np.zeros((h, w, 4), np.uint8)
            wm = white[sy - y0:sy - y0 + h, sx - x0:sx - x0 + w]
            km = keepm[sy - y0:sy - y0 + h, sx - x0:sx - x0 + w]
            rgba[wm, ...] = 255
            rgba[..., 3] = km * 255
            crop = Image.fromarray(rgba)
        src = 'gfx/save/%s.png' % name
        crop.save(os.path.join(ROOT, 'assets', src))
        sprites.append({'name': name, 'src': src, 'x': sx, 'y': sy, 'w': w, 'h': h, 'mode': mode})
        print('  sprite %-9s %s %d %d %d %d' % (name, mode, sx, sy, w, h))

    # ---- chrome:擦除 op 格 + 精灵窗 + 黄条(存未选中态纯蓝) ----
    chrome = img.copy()
    for name, (x0, y0, x1, y1), mode in SPRITES:
        fill = COLORS['blue'] if mode == 'mask' else tuple(
            T.dominant_bg(img, x0, y0, x1 - x0, y1 - y0, (1, 2, 3)))
        chrome[y0:y1, x0:x1] = fill
    for o in ops:
        w, h = (16, 11) if o['t'] == 'cjk' else (8, 11)
        fg = COLORS[o['color']]
        chrome[o['y']:o['y'] + h, o['x']:o['x'] + w] = T.dominant_bg(img, o['x'], o['y'], w, h, fg)
    chrome[bar['y']:bar['y'] + bar['h'], bar['x']:bar['x'] + bar['w']] = COLORS['blue']

    Image.fromarray(chrome).save(CHROME)

    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    doc = {
        'ref': 'assets/refs/save_dialog.png',
        'selbar': dict(bar, pitch=ROW_PITCH, rows=ROWS),
        'ops': ops,
        'sprites': sprites,
    }
    with open(OUT_JSON, 'w') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)

    # ---- 自证:chrome + 动态回放(sel=0) == 参考帧 ----
    out = chrome.copy()
    out[bar['y']:bar['y'] + bar['h'], bar['x']:bar['x'] + bar['w']] = COLORS['yellow']
    for o in ops:
        col = np.array(COLORS[o['color']], np.uint8)
        w, h = (16, 11) if o['t'] == 'cjk' else (8, 11)
        key = rev[o['ch']] if o['t'] == 'cjk' else rev_a[o['ch']]
        mask = np.frombuffer(key, np.uint8).reshape(h, w)
        out[o['y']:o['y'] + h, o['x']:o['x'] + w][mask.astype(bool)] = col
    for s in sprites:
        crop = np.array(Image.open(os.path.join(ROOT, 'assets', s['src'])))
        if s['mode'] == 'rect':
            out[s['y']:s['y'] + s['h'], s['x']:s['x'] + s['w']] = crop[..., :3]
        else:
            a = crop[..., 3] > 0
            sub = out[s['y']:s['y'] + s['h'], s['x']:s['x'] + s['w']]
            sub[a] = crop[..., :3][a]

    diff = int((np.abs(out.astype(int) - img.astype(int)).sum(2) > 0).sum())
    if diff:
        dm = np.abs(out.astype(int) - img.astype(int)).sum(2) > 0
        Image.fromarray((dm * 255).astype(np.uint8)).save('/tmp/eydrun/save_diff.png')
        ys, xs = np.where(dm)
        for y in sorted(set(ys.tolist()))[:40]:
            r = xs[ys == y]
            print('  diff y%d n=%d x%d..%d' % (y, len(r), r.min(), r.max()))
    assert diff == 0, 'chrome+回放 与参考帧不一致: %d px' % diff

    print('ops: %d (cjk %d ascii %d), sprites: %d' % (
        len(ops), sum(1 for o in ops if o['t'] == 'cjk'),
        sum(1 for o in ops if o['t'] == 'ascii'), len(sprites)))
    print('chrome+回放 diff = 0 ✓')


if __name__ == '__main__':
    main()
