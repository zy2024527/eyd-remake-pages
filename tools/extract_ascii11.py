#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EYD ASCII 半角位图字模提取(步骤 7b 附带)。

位置:MAIN.EXE fo **0x4FBB0**,步长 **12 字节**(11 行 × 8px + 1 填充),
码位 **0x20..0x7F**(ASCII),高位在左(MSB first)。

来源:实机面板数字「5」/「1」/「/」的 11 行位图反查命中。

产出:assets/gfx/font/ascii11.json
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXE = ROOT.parent / 'eyd' / 'MAIN.EXE'
OUT = ROOT / 'assets' / 'gfx' / 'font' / 'ascii11.json'

BASE = 0x4FBB0
STRIDE = 12
ROWS = 11
FIRST, LAST = 0x20, 0x7F


def main():
    ex = EXE.read_bytes()
    glyphs = {}
    for c in range(FIRST, LAST + 1):
        off = BASE + c * STRIDE
        glyphs[c] = list(ex[off:off + ROWS])
    data = {
        'source': 'MAIN.EXE',
        'base_offset': BASE,
        'stride': STRIDE,
        'rows': ROWS,
        'cell_w': 8,
        'first': FIRST,
        'last': LAST,
        'note': 'ASCII 半角位图,8×11,MSB-first,每字符 12B(11B 位图 + 1B 填充)',
        'glyphs': {str(k): v for k, v in glyphs.items()},
    }
    OUT.write_text(json.dumps(data, indent=1), encoding='utf-8')
    print('ASCII 字模 →', OUT.relative_to(ROOT), len(glyphs), '字符')


if __name__ == '__main__':
    main()
