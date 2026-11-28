#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MAIN.EXE 密码屏 16×14 大字字模表 → assets/gfx/font/password14.json

格式(逆向结论,docs/runtime-notes.md):MAIN.EXE 文件偏移 0xA115 起为定长 30B 记录:
    [2B 码 Big5][28B 位图 = 14 行 × u16 BE(16px,高位在左)]
以 0xFFFF 结束,共 17 条:請輸入正确密碼金木水火土日月天地人(= 密码屏专用字集)。
实机校验:密码屏「請」与表内位图逐像素一致(14 行全对)。

另含半角标点「:」「「」「」」 —— 这三个不在任何字模表(STDCP12.PAT/MAIN.EXE 均无),
系画线原语绘制;位图取自 DOSBox-X 实机截图反推固化(14 行 × 8px)。

输出 JSON:
  {source, note, glyphs: {字: [14 行 hex, 16bit]}, halfwidth: {字: [14 行 hex, 8bit]}}

用法: python3 extract_password14.py [游戏目录] [assets 目录]
"""
import os, sys, struct, json

GAME = sys.argv[1] if len(sys.argv) > 1 else '/home/zy/game/eyd'
ASSETS = sys.argv[2] if len(sys.argv) > 2 else \
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets')
OUT = os.path.join(ASSETS, 'gfx', 'font')
os.makedirs(OUT, exist_ok=True)

exe = open(os.path.join(GAME, 'MAIN.EXE'), 'rb').read()
OFF = 0xA115
glyphs = {}
while True:
    code = struct.unpack('>H', exe[OFF:OFF + 2])[0]
    if code == 0xFFFF:
        break
    ch = bytes([code >> 8, code & 0xFF]).decode('big5')
    rows = [struct.unpack('>H', exe[OFF + 2 + r * 2:OFF + 4 + r * 2])[0] for r in range(14)]
    glyphs[ch] = ['%04X' % v for v in rows]
    OFF += 30

# 半角标点(画线原语;实机截图反推):14 行 × 8px,高位在左
def hw(rows):
    return ['%02X' % v for v in rows]
halfwidth = {
    ':':  hw([0x00, 0x00, 0x30, 0x30, 0x30, 0x30, 0x00, 0x00, 0x00, 0x00, 0x30, 0x30, 0x30, 0x30]),  # cols 2..3 of 8
    '「':  hw([0x78, 0x78, 0x60, 0x60, 0x60, 0x60, 0x60, 0x60, 0x60, 0x60, 0x60, 0x60, 0x78, 0x78]),
    '」':  hw([0x78, 0x78, 0x18, 0x18, 0x18, 0x18, 0x18, 0x18, 0x18, 0x18, 0x18, 0x18, 0x78, 0x78]),
}

data = {
    'source': 'MAIN.EXE@0xA115(%d records) + 半角标点为画线原语(实机截图反推固化)' % len(glyphs),
    'glyph_w': 16, 'glyph_h': 14, 'halfwidth_w': 8,
    'glyphs': glyphs, 'halfwidth': halfwidth,
}
path = os.path.join(OUT, 'password14.json')
json.dump(data, open(path, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
print('password14.json: %d 全角 + %d 半角 -> %s' % (len(glyphs), len(halfwidth), path))
