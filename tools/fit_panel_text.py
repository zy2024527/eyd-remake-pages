#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
面板文字逐字定位反推(7b 收尾用)—— 对称差版。

与 js/font.js 同口径(ASCII = ascii11.json 8×11, CJK = atlas.png 16×11),
对实机帧每行文字做逐字 DP 对齐,代价 = 字模与实机墨迹的**对称差**
(既罚「字模画在空白」也罚「实机有墨而字模没画」),并搜索 y 偏移,
从而定准起点 x / y 与空格宽度,并暴露选错的字形。
"""
import json
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ATLAS = ROOT / 'assets' / 'gfx' / 'font' / 'atlas.png'
IDX = ROOT / 'assets' / 'gfx' / 'font' / 'index.json'
ASCII11 = ROOT / 'assets' / 'gfx' / 'font' / 'ascii11.json'
REAL = ROOT / 'docs' / 'reference' / 'real_map.png'

COLS, CW, CH = 64, 16, 11
SPACE_WIDTHS = (8, 16, 24, 32, 40, 48, 56, 64, 72)


def load_glyphs():
    at = Image.open(ATLAS).convert('RGB')
    gmap = json.loads(IDX.read_text(encoding='utf-8'))['map']
    ac = json.loads(ASCII11.read_text(encoding='utf-8'))['glyphs']

    def bit(x, y):
        return 1 if at.getpixel((x, y)) != (0, 0, 0) else 0

    def cjk(ch):
        i = gmap.get(ch)
        if i is None:
            return None
        x0, y0 = (i % COLS) * CW, (i // COLS) * CH
        return [[bit(x0 + x, y0 + y) for x in range(CW)] for y in range(CH)]

    def asc(ch):
        g = ac.get(str(ord(ch)))
        return None if g is None else [
            [1 if (g[y] >> (7 - b)) & 1 else 0 for b in range(8)] for y in range(11)]

    return lambda ch: (asc(ch) if ord(ch) < 0x80 else cjk(ch))


def cost_sym(bm, x, ref, W, H):
    """对称差:字模墨迹 ∪ 实机墨迹 的不一致像素数(限于字模覆盖列)"""
    if bm is None:
        return 0
    c = 0
    for y in range(min(H, len(bm))):
        row = bm[y]
        for dx in range(len(row)):
            xx = x + dx
            if 0 <= xx < W:
                if row[dx] != ref[y][xx]:
                    c += 1
            elif row[dx]:
                c += 1
    return c


def fit(glyph, text, x_lo, x_hi, y_lo, y_hi):
    im = Image.open(REAL).convert('RGB')
    best = None
    for y0 in range(y_lo, y_hi):
        H = 11
        ref = [[1 if im.getpixel((x, y0 + y)) != (0, 0, 0) else 0
                for x in range(x_lo, x_hi)] for y in range(H)]
        W = x_hi - x_lo
        hist = [{(0, s): (0, None) for s in range(0, W - 8)}]
        for i, ch in enumerate(text):
            bm = glyph(ch)
            widths = SPACE_WIDTHS if ch == ' ' else ((8,) if ord(ch) < 0x80 else (16,))
            ndp = {}
            for (gi, x), (c, _) in hist[-1].items():
                for w in widths:
                    nc = c + cost_sym(bm, x, ref, W, H)
                    key = (i + 1, x + w)
                    if key not in ndp or nc < ndp[key][0]:
                        ndp[key] = (nc, (gi, x))
            hist.append(ndp)
        fin = [(c, x) for (gi, x), (c, _) in hist[-1].items() if gi == len(text)]
        if not fin:
            continue
        c, x_end = min(fin)
        if best is None or c < best[0]:
            pos = (len(text), x_end)
            chain = []
            for i in range(len(text) - 1, -1, -1):
                prev = hist[i + 1][pos][1]
                chain.append((prev[1], pos[1] - prev[1]))
                pos = prev
            chain.reverse()
            best = (c, y0, chain)
    return best


def main():
    glyph = load_glyphs()
    rows = [
        ('date',  '1582年 6月 15日', 15, 20),
        ('names', '—————乙丁 主公', 32, 37),
        ('stat1', '等級 1 體力  25/ 25', 46, 51),
        ('stat2', '法力  10/ 10', 60, 65),
        ('gold',  '金：        50', 166, 171),
    ]
    out = {}
    for rid, text, ylo, yhi in rows:
        c, y0, chain = fit(glyph, text, 448, 617, ylo, yhi)
        buf = []
        for ch, (x, w) in zip(text, chain):
            if ch == ' ':
                buf.append('\u3000' * (w // 16))
                if w % 16:
                    buf.append(' ')
            else:
                buf.append(ch)
        new_text = ''.join(buf)
        x0 = 448 + chain[0][0]
        out[rid] = {'x': x0, 'y': y0, 'text': new_text}
        print('%-6s 代价 %-3d x=%d y=%d  %r' % (rid, c, x0, y0, new_text))
        print('        字位:', [(448 + x, w) for x, w in chain])
    Path('/tmp/eydrun/panel_fit.json').write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print('\n→ /tmp/eydrun/panel_fit.json')


if __name__ == '__main__':
    main()
