#!/usr/bin/env python3
"""选字格(請輸入姓名/請選擇國字)抄录建模 —— 复用 extract_town 的字模掩码反查。

输入:assets/refs/namegrid.png(640×200 实机帧,.work/rec/f0008)
输出:assets/gfx/namegrid_chrome.png(静态底图)
      assets/data/namegrid.json({ref, cursor, ops})
自证:chrome + 回放(ops 白字 + 光标格黄字重画)== 参考帧(0 px)才落盘。

动态元素建模(与 save 屏同法):
  - 光标 = 整格字形改画黄色(白→黄同掩码覆盖,像素精确)
  - ops 全存白字;JSON cursor={x,y} = 初始光标格;JS 移光标时在新格黄字覆盖
布局(逐像素量定):
  - 上框 y24..55:「請輸入姓名:」白字行 + 绿名字下划线 x205..434
  - 大框 y62..191:标题「請選擇國字」y70;字格 8 列(x=168+40c)× 8 行(y=88+12r)
  - 底行 r=7:5 单字 + 「前頁」「後頁」「結束」各 2 字(16px 字距)
"""
import os
import sys
import json
from collections import Counter
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import extract_town as T  # noqa: E402  复用 load_masks/scan/dominant_bg/_is_junk

REF = os.path.join(ROOT, 'assets/refs/namegrid.png')
OUT_CHROME = os.path.join(ROOT, 'assets/gfx/namegrid_chrome.png')
OUT_JSON = os.path.join(ROOT, 'assets/data/namegrid.json')

W, H = 640, 200
CW, CH = 16, 11

# 文本带(严格避开抖动边框/框线)
REGIONS = [
    (210, 26, 312, 40),    # 「請輸入姓名:」(x0=210 避开 x205..207 抖动)
    (270, 68, 370, 82),    # 「請選擇國字」标题
]
GRID_X0, GRID_Y0 = 168, 88
COL_PITCH, ROW_PITCH = 40, 12
for _r in range(8):
    REGIONS.append((152, GRID_Y0 + _r * ROW_PITCH, 487, GRID_Y0 + _r * ROW_PITCH + CH))


def erase(img, x, y, w, h, fg):
    bg = T.dominant_bg(img, x, y, w, h, fg)
    img[y:y + h, x:x + w] = bg


def main():
    ref = np.array(Image.open(REF).convert('RGB'))
    cjk, asc = T.load_masks()
    white = T.COLORS['white']
    yellow = T.COLORS['yellow']

    ops = []        # (x, y, ch, is_sel)  is_sel=光标格(黄底黑字反显)
    cursor = None   # (x, y) 光标格左上

    # ---- 白字 ----
    for region in REGIONS:
        cjk_hits = T.scan(ref, white, cjk, CW, CH, region)
        for (x, y, ch) in cjk_hits:
            ops.append((x, y, ch, False))
        for (x, y, ch) in T.scan(ref, white, asc, 8, 11, region):
            if any(abs(x - ox) < CW and abs(y - oy) < CH for (ox, oy, _) in cjk_hits):
                continue
            ops.append((x, y, ch, False))

    # ---- 光标 = 黄底 16×12 块 + 黑字形(避开黄蓝抖动边框列 x152..487 内) ----
    yel = np.all(ref == np.array(yellow), axis=2)
    inner = np.zeros_like(yel)
    inner[64:189, 152:487] = True
    yel_i = yel & inner
    if not yel_i.any():
        raise SystemExit('未找到光标黄块')
    ys, xs = np.where(yel_i)
    bx, by = int(xs.min()), int(ys.min())
    bw, bh = int(xs.max()) - bx + 1, int(ys.max()) - by + 1
    if (bw, bh) != (16, 12):
        raise SystemExit('黄块几何异常: %dx%d @(%d,%d)' % (bw, bh, bx, by))
    cursor = (bx, by)
    # 黑字形反查(16×11 @ 黄块左上)
    blk = np.all(ref == 0, axis=2)
    key = bytes(blk[by:by + CH, bx:bx + CW].astype(np.uint8).flatten())
    if key not in cjk:
        # 试 ASCII 8×11
        key8 = bytes(blk[by:by + 11, bx:bx + 8].astype(np.uint8).flatten())
        if key8 in asc:
            ch = asc[key8][0]
        else:
            raise SystemExit('光标字形掩码反查失败 @(%d,%d)' % (bx, by))
    else:
        ch = cjk[key][0]
    ops.append((bx, by, ch, True))

    if cursor is None:
        raise SystemExit('未找到光标格(黄字)')
    ops.sort(key=lambda t: (t[1], t[0]))

    # ---- 残留字形普查:掩码反查漏配的字形改收 bmp op(禁止藏进 chrome)----
    # 槽位集:字格 8×8 + 底行 2 字命令槽 + 提示行/标题行
    slots = [(168 + 40 * c, 88 + 12 * r) for r in range(8) for c in range(8)]
    slots += [(x, 172) for x in (384, 424, 464)]
    slots += [(216 + 16 * k, 28) for k in range(6)]
    slots += [(280 + 16 * k, 70) for k in range(5)]
    have = {(x, y) for (x, y, ch, s) in ops}
    white_ink = np.all(ref == np.array(white), axis=2)
    black_ink = np.all(ref == 0, axis=2)
    for (sx, sy) in slots:
        if (sx, sy) in have:
            continue
        ink = white_ink[sy:sy + CH, sx:sx + CW] | (
            black_ink[sy:sy + CH, sx:sx + CW] if (sx, sy) == cursor else False)
        if ink.any():
            ops.append((sx, sy, 'bmp:' + ','.join(
                '%04x' % int(''.join('1' if v else '0' for v in row), 2)
                for row in ink.astype(np.uint8)), False))
    ops.sort(key=lambda t: (t[1], t[0]))

    # ---- 擦除字形 → chrome ----
    chrome = ref.copy()
    for (x, y, ch, is_sel) in ops:
        if is_sel:
            # 光标格:整块 16×12 黄块+黑字填回背景(底色从块外一圈取)
            x0, y0 = max(0, x - 2), max(0, y - 2)
            ring = [tuple(p) for p in ref[y0:y + 14, x0:x + 18].reshape(-1, 3)]
            cnt = Counter(ring)
            for bad in (tuple(yellow), (0, 0, 0)):
                cnt.pop(bad, None)
            bg = cnt.most_common(1)[0][0]
            chrome[y:y + 12, x:x + 16] = bg
        else:
            if ch.startswith('bmp:'):
                bg = T.dominant_bg(ref, x, y, CW, CH, np.array(white))
                rows = [int(v, 16) for v in ch[4:].split(',')]
                for dy, v in enumerate(rows):
                    for dx in range(CW):
                        if v & (0x8000 >> dx):
                            chrome[y + dy, x + dx] = bg
            else:
                erase(chrome, x, y, CW if ord(ch) > 0x7F else 8, CH, np.array(white))

    # ---- chrome 洁净断言:所有槽位窗内不得残留白/黑/黄墨(堵「漏配字形藏进 chrome」）----
    cw_ = np.all(chrome == np.array(white), axis=2)
    cb_ = np.all(chrome == 0, axis=2)
    cy_ = np.all(chrome == np.array(yellow), axis=2)
    for (sx, sy) in slots:
        if cw_[sy:sy + CH, sx:sx + CW].any() or cb_[sy:sy + CH, sx:sx + CW].any() \
                or cy_[sy:sy + 12, sx:sx + CW].any():
            raise SystemExit('chrome 残留墨 @(%d,%d)' % (sx, sy))

    # ---- 自证:chrome + 回放 == 参考帧 ----
    reimg = Image.new('RGB', (W, H))
    reimg.paste(Image.fromarray(chrome.astype(np.uint8)), (0, 0))
    # 直接逐像素重画(掩码上色)做回放自证
    atlas = np.array(Image.open(os.path.join(ROOT, 'assets/gfx/font/atlas.png')).convert('RGB'))
    idx = json.load(open(os.path.join(ROOT, 'assets/gfx/font/index.json')))
    amap = idx['map'] if 'map' in idx else idx
    a11 = json.load(open(os.path.join(ROOT, 'assets/gfx/font/ascii11.json')))
    gl = a11['glyphs'] if 'glyphs' in a11 else a11

    arr = np.array(reimg).copy()
    for (x, y, ch, is_sel) in ops:
        if is_sel:
            arr[y:y + 12, x:x + 16] = np.array(yellow, dtype=np.uint8)  # 黄块
        col = np.array((0, 0, 0) if is_sel else white, dtype=np.uint8)   # 黑/白字形
        if ch.startswith('bmp:'):
            for dy, v in enumerate(int(v, 16) for v in ch[4:].split(',')):
                for dx in range(16):
                    if v & (0x8000 >> dx):
                        arr[y + dy, x + dx] = col
        elif ord(ch) > 0x7F:
            i = amap[ch]
            r, c = divmod(i, 64)
            cell = atlas[r * 11:r * 11 + 11, c * 16:c * 16 + 16]
            m = np.all(cell == 255, axis=2)
            for dy in range(11):
                for dx in range(16):
                    if m[dy, dx]:
                        arr[y + dy, x + dx] = col
        else:
            rows = gl[str(ord(ch))]
            for dy, v in enumerate(rows):
                v = int(v, 16) if isinstance(v, str) else int(v)
                for dx in range(8):
                    if v & (0x80 >> dx):
                        arr[y + dy, x + dx] = col

    diff = np.abs(arr.astype(int) - ref.astype(int)).max(2) > 30
    n = int(diff.sum())
    if n != 0:
        Image.fromarray((diff * 255).astype(np.uint8)).save('/tmp/eydrun/namegrid_diff.png')
        ys, xs = np.where(diff)
        print('FAIL: 回放差异 %d px' % n)
        for yy in sorted(set(ys.tolist()))[:10]:
            xx = xs[ys == yy]
            print('  y=%d x=%d..%d' % (yy, xx.min(), xx.max()))
        raise SystemExit(1)

    # ---- 落盘 ----
    Image.fromarray(chrome.astype(np.uint8)).save(OUT_CHROME)
    out = {
        'ref': 'assets/refs/namegrid.png',
        'cell': [CW, CH],
        'grid': {'x0': GRID_X0, 'y0': GRID_Y0, 'col_pitch': COL_PITCH,
                 'row_pitch': ROW_PITCH, 'cols': 8, 'rows': 8},
        'cursor': {'x': cursor[0], 'y': cursor[1], 'w': 16, 'h': 12},
        'ops': [dict({'x': x, 'y': y, 'ch': ch, 'sel': is_sel},
                    **({'form': 'atlas'} if ch == '：' else {}))
                for (x, y, ch, is_sel) in ops],
    }
    json.dump(out, open(OUT_JSON, 'w'), ensure_ascii=False, indent=1)
    print('OK 0 px  ops=%d  cursor=%s ch=%s' % (len(ops), cursor, ops[-1][2]))
    for (x, y, ch, is_sel) in ops:
        print('   (%3d,%3d) %s%s' % (x, y, ch, '  ← 光标(黄底黑字)' if is_sel else ''))


if __name__ == '__main__':
    main()
