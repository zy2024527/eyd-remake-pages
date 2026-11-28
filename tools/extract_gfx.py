#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""提取全部图形资源 → assets/gfx/

- assets/gfx/npk/           NPK 图像(单图直接 PNG;多图文件按 0x400 对齐流逐张)
- assets/gfx/dat/           图形 DAT(拼图 montage + CHARAGRP 逐条)
- assets/gfx/dat/*.txt      (数据类 dump 由 extract_data.py 归位,这里只跑图形)

用法: python3 extract_gfx.py [游戏目录] [assets 目录]
解码规格见 docs/formats-findings.md §1、§2.2。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import npk_decode as N
import gfx_lib as G

GAME = sys.argv[1] if len(sys.argv) > 1 else '/home/zy/game/eyd'
ASSETS = sys.argv[2] if len(sys.argv) > 2 else \
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets')

NPK_DIR = os.path.join(ASSETS, 'gfx', 'npk')
GFX_DAT = os.path.join(ASSETS, 'gfx', 'dat')
DATA_DIR = os.path.join(ASSETS, 'data')
for d in (NPK_DIR, GFX_DAT, DATA_DIR):
    os.makedirs(d, exist_ok=True)

# 单图 NPK(头 w/h + token 流,消费字节 == 文件长)
SINGLE = ['KOEI', 'C1993', 'LOGO', 'PRESENTS', 'REKOEI', 'EIJI', 'FROM_ITS',
          'SWAKUGRP', 'MWAKUGRP']
# 多图文件:0x400 对齐的 NPK 流串联
MULTI = [('OPEN', 'DAT'), ('END', 'DAT'), ('GRAPH', 'NPK')]

def save_stream(data, off, path):
    w, h, canvas, end = N.decode(data, off)
    px = N.to_pixels(w, h, canvas)
    N.write_png(px, w, h, path, scale=1)
    return w, h, end

def extract_npk():
    n = 0
    for name in SINGLE:
        p = os.path.join(GAME, name + '.NPK')
        d = open(p, 'rb').read()
        w, h, end = save_stream(d, 0, os.path.join(NPK_DIR, name + '.png'))
        assert end == len(d), (name, end, len(d))
        print('NPK  %-10s %dx%d  字节精确 ✓' % (name, w, h))
        n += 1
    for name, ext in MULTI:
        d = open(os.path.join(GAME, name + '.' + ext), 'rb').read()
        sub = os.path.join(NPK_DIR, name.lower())
        os.makedirs(sub, exist_ok=True)
        cnt = 0
        off = 0
        while off + 4 <= len(d):
            try:
                w, h, end = save_stream(d, off, os.path.join(sub, '%05d_%dx%d.png' % (off, w, h)))
                cnt += 1
                off = (end + 0x3ff) & ~0x3ff   # 下一个 0x400 对齐
            except Exception:
                off += 0x400
        print('NPK  %-10s %d 流 -> %s/' % (name + '.' + ext, cnt, sub))
        n += cnt
    return n

def extract_dat():
    G.GAME_DIR, G.OUT_DIR = GAME, GFX_DAT
    out = []
    for k in ('MAPGRP', 'DANGRP', 'SENGRPA', 'SENGRPB', 'SENGRPC', 'SENGRPJ',
              'KAOGRP', 'CARDGRP', 'CHARAGRP', 'DKAZARI', 'HEXGRP', 'YUUGRP'):
        n, desc = G.TARGETS[k]()
        print('DAT  %-9s %s  (%s)' % (k, n, desc))
        out.append(n)
    return out

if __name__ == '__main__':
    a = extract_npk()
    b = extract_dat()
    print('NPK 流 %d 张;图形 DAT 目标 %d 个 → %s' % (a, len(b), GFX_DAT))
