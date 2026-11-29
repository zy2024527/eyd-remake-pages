#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
伊忍道 (KOEI 1991, DOS) — DANJON.DAT (地下城数据) 提取器。

解析依据 = MAIN.EXE 反汇编/反编译（详见 docs/danjon-format.md）：
  * 记录装载器 FUN_48c9_1ac6   (MAIN.EXE fo 0x41696)
  * 子块装载器 FUN_48c9_0e14   (fo 0x409E4)
  * RLE 解码器   FUN_48c9_0c78 (fo 0x40848)

文件布局（全部经 18 条记录 / 90 个子块逐一校验）：
  [u16le x 18]              记录偏移表（相对文件头，末记录终点 = 文件长）
  记录：
    [u8   N]                子块（楼层）数, N <= 8
    [u16le x N]             子块起始偏移表（相对记录起点；末子块终点 = 记录长）
    [u8 W][u8 H]            地形网格 宽/高（网格步长 = W）
    [u8 X0][u8 Y0]          玩家初始坐标（半格坐标系, 0..2W-1 / 0..2H-1）
    [u8 FLOOR0]             初始子块号（楼层）
    [u8 x 40]               类型属性表: 索引 type-0x15 (type=0x15..0x3C)
    [u8 F]                  可行走显示码下限（display_code >= F 为地面）
    [u8 x 432]              地形属性表: 108 种地形 x 4 字节显示码（象限 0..3）
    子块 x N：
      [u8 n5][u8 n74][u8 n4][u8 n3]      各条目数组计数
      [5 x n5]   事件触发: (x, y, type, p1, p2)      —— 踩点触发 (FUN_48c9_12b6)
      [74 x n74] 文本事件: (x, y, mask, text[71])，整条 ^0x1d  —— (FUN_48c9_1562)
      [4 x n4]   旗标触发: (x, y, kind, flag)        —— (FUN_48c9_0702/0966)
      [3 x n3]   物件/角色: (x, y, type)             —— (FUN_48c9_01d0 叠加层)
      [u8 x 10]  遇敌权重表（50%/34%/16% 三段抽样, FUN_48c9_1822）
      [u16le rle_in_size][RLE 数据]   -> 解出 W*H 个地形号 (0..107)

RLE（严格按 FUN_48c9_0c78 反汇编）：
  输入 = u16le in_size，然后恰好消耗 in_size 字节：
    token <= 0x7F : 游程   —— 输出 token 值重复 (下一字节) 次
    token >  0x7F : 字面值 —— 输出 1 个字节 (token - 0x80)
  输出缓冲 0xC412，长度必须恰好 == W*H。

用法：
  python3 tools/extract_danjon.py            # 读 GAME_DIR/DANJON.DAT，产出 JSON+PNG
  GAME_DIR=/path python3 tools/extract_danjon.py
输出：
  assets/data/danjon.json            完整结构化数据（含全部网格与条目）
  assets/gfx/danjon/danjon_NN.png    每个地下城 1 张瓦片网格图（多楼层纵向堆叠）
"""
import json
import os
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

GAME_DIR = os.environ.get('GAME_DIR', '/home/zy/game/eyd')
SRC = os.path.join(GAME_DIR, 'DANJON.DAT')
DATA_OUT = os.environ.get('DANJON_JSON', os.path.join(ROOT, 'assets', 'data', 'danjon.json'))
GFX_OUT = os.environ.get('DANJON_GFX', os.path.join(ROOT, 'assets', 'gfx', 'danjon'))

# 任务指定调色板；瓦片号 -> 颜色 = palette[tile % 8]
PAL = [(0, 0, 0), (85, 85, 255), (85, 255, 85), (85, 255, 255),
       (255, 85, 85), (255, 255, 255), (255, 255, 255), (255, 255, 255)]
SCALE = 8  # 每格 8x8 像素（仅为可视；精确网格在 danjon.json）


# ------------------------------------------------------------------ RLE
def rle_decode(payload):
    """按 FUN_48c9_0c78 严格解码。返回 (输出字节, 实际消耗输入字节数)。
    in_size 之外不得有多余字节；解码过程不得越过 in_size。"""
    if len(payload) < 2:
        raise ValueError('RLE: payload < 2 bytes')
    in_size = struct.unpack_from('<H', payload, 0)[0]
    i = 2
    consumed = 0
    out = bytearray()
    while consumed < in_size:
        if i >= len(payload):
            raise ValueError('RLE: 输入提前耗尽 (consumed=%d in_size=%d)' % (consumed, in_size))
        tok = payload[i]; i += 1; consumed += 1
        if tok > 0x7F:
            out.append(tok - 0x80)
        else:
            if i >= len(payload):
                raise ValueError('RLE: 游程缺长度字节')
            ln = payload[i]; i += 1; consumed += 1
            out += bytes([tok]) * ln
    if consumed != in_size:
        raise ValueError('RLE: 消耗 %d != in_size %d' % (consumed, in_size))
    if i != len(payload):
        raise ValueError('RLE: in_size 之后残留 %d 字节' % (len(payload) - i))
    return bytes(out), consumed


# ------------------------------------------------------------------ PNG
def save_png(px, w, h, path, scale=SCALE):
    """纯 zlib PNG 写出（无第三方依赖）。px = 行优先调色板索引。"""
    ow, oh = w * scale, h * scale
    raw = bytearray()
    for y in range(oh):
        raw.append(0)  # filter: None
        sy = y // scale
        row = px[sy * w:(sy + 1) * w]
        for v in row:
            r, g, b = PAL[v & 7]
            raw += bytes((r, g, b)) * scale

    def chunk(tag, data):
        return (struct.pack('>I', len(data)) + tag + data
                + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff))

    ihdr = struct.pack('>IIBBBBB', ow, oh, 8, 2, 0, 0, 0)
    png = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr)
           + chunk(b'IDAT', zlib.compress(bytes(raw), 9)) + chunk(b'IEND', b''))
    with open(path, 'wb') as f:
        f.write(png)


# ------------------------------------------------------------------ parse
def decode_text(raw71):
    """文本区（71 字节）-> (utf-8 文本, hex)。整条 74 字节均已 ^0x1d 解码。"""
    body = raw71.split(b'\x00')[0]
    try:
        text = body.decode('cp932')
    except UnicodeDecodeError:
        text = body.decode('cp932', 'replace')
    return text, raw71.hex()


def parse(data):
    records = []
    check = {'records': 0, 'subblocks': 0, 'rle_ok': 0, 'grid_len_ok': 0,
             'coords_ok': 0, 'head_ok': 0}

    rec_offs = list(struct.unpack_from('<18H', data, 0))
    assert len(data) > 36, 'file too small'
    ends = rec_offs[1:] + [len(data)]
    for k in range(len(ends) - 1):
        assert 36 <= rec_offs[k] < ends[k] <= len(data), 'record bounds'
    assert rec_offs[0] == 36, 'first record must start at 36'

    for rid in range(18):
        r0, rend = rec_offs[rid], ends[rid]
        N = data[r0]
        assert 1 <= N <= 8, 'N=%d out of 1..8 (record %d)' % (N, rid)   # 0x8122..0x8131 = 8 u16
        sub = [struct.unpack_from('<H', data, r0 + 1 + 2 * i)[0] for i in range(N)] + [rend - r0]

        p = r0 + 1 + 2 * N
        W, H = data[p], data[p + 1]
        X0, Y0, FLOOR0 = data[p + 2], data[p + 3], data[p + 4]
        type_attr = list(data[p + 5:p + 45])       # DGROUP 0x813c+0x8150, 40B
        F = data[p + 45]                          # DGROUP 0x813b
        terrain_attr = [list(data[p + 46 + 4 * i:p + 50 + 4 * i]) for i in range(108)]  # DGROUP 0xd998

        head_end = 479 + 2 * N
        assert sub[0] == head_end, 'record %d: first sub-block offset %d != head %d' % (rid, sub[0], head_end)
        assert FLOOR0 < N, 'record %d: initial floor %d >= N %d' % (rid, FLOOR0, N)
        # type_attr 是位域(bit7 阻挡/bit6 可清除/bits0-2 行为类)，不做取值范围断言
        assert all(c <= 40 for row in terrain_attr for c in row), 'display code out of range'
        check['head_ok'] += 1

        blocks = []
        for bi in range(N):
            s, e = sub[bi], sub[bi + 1]
            seg = data[r0 + s:r0 + e]
            n5, n74, n4, n3 = seg[0], seg[1], seg[2], seg[3]
            q = 4

            events5 = []
            for i in range(n5):
                x, y, t, p1, p2 = seg[q:q + 5]
                events5.append({'x': x, 'y': y, 'type': t, 'p1': p1, 'p2': p2})
                q += 5

            messages = []
            for i in range(n74):
                # 整条 74 字节（含 x,y,mask 头）在装载时 ^0x1d (FUN_48c9_0e14)
                dec = bytes(b ^ 0x1D for b in seg[q:q + 74])
                x, y, mask = dec[0], dec[1], dec[2]
                text, text_hex = decode_text(dec[3:74])
                messages.append({'x': x, 'y': y, 'mask': mask, 'text': text, 'text_hex': text_hex})
                q += 74

            triggers4 = []
            for i in range(n4):
                x, y, kind, flag = seg[q:q + 4]
                triggers4.append({'x': x, 'y': y, 'kind': kind, 'flag': flag})
                q += 4

            overlays3 = []
            for i in range(n3):
                x, y, t = seg[q:q + 3]
                attr = type_attr[t - 0x15] if 0x15 <= t <= 0x3C else None
                overlays3.append({
                    'x': x, 'y': y, 'type': t, 'attr': attr,
                    'blocks': None if attr is None else bool(attr & 0x80),
                    'clearable': None if attr is None else bool(attr & 0x40),
                    'class': None if attr is None else attr & 7,
                })
                q += 3

            tail10 = list(seg[q:q + 10]); q += 10
            payload = seg[q:]
            grid, consumed = rle_decode(payload)
            assert len(grid) == W * H, (
                'rec%d blk%d: grid %d != W*H %d' % (rid, bi, len(grid), W * H))
            check['rle_ok'] += 1
            check['grid_len_ok'] += 1
            assert len(payload) == 2 + consumed, 'RLE 尾部残留'

            for lst in (events5, triggers4, overlays3, messages):
                for o in lst:
                    assert o['x'] < 2 * W and o['y'] < 2 * H, (
                        'rec%d blk%d: coord (%d,%d) out of 2W x 2H' % (rid, bi, o['x'], o['y']))
                    check['coords_ok'] += 1

            blocks.append({
                'index': bi,
                'file_offset': r0 + s,
                'length': e - s,
                'counts': {'events5': n5, 'messages': n74,
                           'triggers4': n4, 'overlays3': n3},
                'events5': events5,
                'messages': messages,
                'triggers4': triggers4,
                'overlays3': overlays3,
                'tail10': tail10,
                'rle': {'in_size': consumed, 'raw_offset': r0 + s + q,
                        'decoded_len': len(grid)},
                'grid': list(grid),
            })
            check['subblocks'] += 1

        records.append({
            'id': rid,
            'world_map_id': WORLD_MAP_IDS[rid],
            'offset': r0,
            'length': rend - r0,
            'sub_block_count': N,
            'sub_block_offsets': sub[:-1],
            'width': W, 'height': H,
            'start_x': X0, 'start_y': Y0,
            'initial_floor': FLOOR0,
            'min_walk_code': F,
            'type_attr': type_attr,
            'terrain_attr': terrain_attr,
            'subblocks': blocks,
        })
        check['records'] += 1

    return records, check


# MAIN.EXE DGROUP 0x86EE: 18 个世界地图格 ID（记录顺序）
WORLD_MAP_IDS = [0x115, 0x6B, 0x1E, 0xE0, 0x9B, 0xA5, 0x171, 0x180,
                 0x2, 0xBC, 0x143, 0xF3, 0x7C, 0x130, 0x39, 0xDE, 0x9A, 0xF4]


def main():
    with open(SRC, 'rb') as f:
        data = f.read()

    records, check = parse(data)

    doc = {
        'source': 'DANJON.DAT',
        'file_size': len(data),
        'record_count': 18,
        'coordinate_system': '半格坐标 (x: 0..2W-1, y: 0..2H-1); 网格坐标 = (x//2, y//2)',
        'type_attr_index': 'attr = type_attr[type - 0x15] (type 0x15..0x3C); bit7=阻挡, bit6=可清除, bits0-2=行为类',
        'palette': PAL,
        'tile_color_rule': 'palette[tile % 8]',
        'verification': check,
        'records': records,
    }

    os.makedirs(os.path.dirname(DATA_OUT), exist_ok=True)
    with open(DATA_OUT, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)

    os.makedirs(GFX_OUT, exist_ok=True)
    pngs = 0
    for rec in records:
        W, H = rec['width'], rec['height']
        floors = rec['subblocks']
        sep = 1
        img_h = sum(H for _ in floors) + sep * (len(floors) - 1)
        px = [0] * (W * img_h)
        y0 = 0
        for blk in floors:
            g = blk['grid']
            for y in range(H):
                for x in range(W):
                    px[(y0 + y) * W + x] = g[y * W + x] % 8
            y0 += H + sep
        save_png(px, W, img_h, os.path.join(GFX_OUT, 'danjon_%02d.png' % rec['id']))
        pngs += 1

    # ---- verification report
    print('DANJON.DAT            : %d bytes' % len(data))
    print('records               : %d' % check['records'])
    print('sub-blocks (floors)   : %d' % check['subblocks'])
    print('RLE decode exact      : %d / %d' % (check['rle_ok'], check['subblocks']))
    print('grid len == W*H       : %d / %d' % (check['grid_len_ok'], check['subblocks']))
    print('record head checks    : %d / 18' % check['head_ok'])
    print('object coords in-bounds: %d entries' % check['coords_ok'])
    print('JSON                  : %s' % DATA_OUT)
    print('PNG                   : %d files -> %s' % (pngs, GFX_OUT))
    return 0


if __name__ == '__main__':
    sys.exit(main())
