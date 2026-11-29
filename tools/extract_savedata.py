#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SAVEDATA.DAT 解析器 —— KOEI《伊忍道》(1991 DOS)

结构(实测):
    SAVEDATA.DAT  = 3 槽 × 6507 B
      槽内:
        off 0x00..0x117  头部(年/月/日/金/等級/属性)
        off 0x11A(282) 起  NPC 记录数组,58 B/条
            rec+9  起 10 B  名字(5 字 × 2B 自定义字模码)
            rec+0  起  9 B  头字段
        末尾 off 6497 = 已存档标志

字模码 → 字符:见 docs/formats-findings.md §2.1
    idx = row*188 + col + base ; row = (lead+addend)&0xFF
    col: '0'..'9'→-0x30, 'A'..'Z'→-0x37, 'a'..'z'→-0x3D, 0x80..0xFD→-0x42

用法:
    python3 tools/extract_savedata.py [SAVEDATA.DAT]
输出:
    assets/data/save_slots.json
"""
import json, os, sys, struct

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

SEGS = [
    (0x8130, 0x826A, 0x7F, 0x000),
    (0x82A0, 0x8391, 0x7E, 0x08C),
    (0x83A0, 0x83BD, 0x7D, 0x16A),
    (0x8430, 0x854F, 0x7D, 0x1B6),
    (0x91A0, 0x91C0, 0x7D, 0x15C),
    (0x92A0, 0xAF68, 0x6E, 0x24E),
    (0xB030, 0xD8C3, 0x50, 0x17C6),
]
SLOT_SIZE = 6507
REC_BASE = 282        # NPC 记录数组起点
REC_SIZE = 58


def load_index():
    p = os.path.join(ROOT, 'assets/gfx/font/index.json')
    with open(p, encoding='utf-8') as f:
        d = json.load(f)
    return {v: k for k, v in d['map'].items()}


REV = None


def code2idx(code):
    for lo, hi, add, base in SEGS:
        if lo <= code <= hi:
            lead, trail = code >> 8, code & 0xFF
            row = (lead + add) & 0xFF
            if 0x30 <= trail <= 0x39:
                col = trail - 0x30
            elif 0x41 <= trail <= 0x5A:
                col = trail - 0x37
            elif 0x61 <= trail <= 0x7A:
                col = trail - 0x3D
            elif 0x80 <= trail <= 0xFD:
                col = trail - 0x42
            else:
                return None
            return row * 188 + col + base
    return None


def decode(b):
    """两字节自定义码 → 字符串(不可解用 '·')"""
    if REV is None:
        raise RuntimeError('index not loaded')
    s = ''
    for i in range(0, len(b) - 1, 2):
        j = code2idx((b[i] << 8) | b[i + 1])
        s += REV.get(j, '□') if j is not None else '·'
    return s


def u16(b, o):
    return b[o] | (b[o + 1] << 8)


def parse_slot(slot, index):
    recs = []
    for o in range(REC_BASE, len(slot) - REC_SIZE, REC_SIZE):
        rec = slot[o:o + REC_SIZE]
        if all(x == 0 for x in rec):
            continue
        name = decode(rec[9:19]).rstrip('·')
        recs.append({
            'raw_hex': rec.hex(' '),
            'offset': o,
            'name': name,
            'head_hex': rec[:9].hex(' '),
            'head_u8': list(rec[:9]),
        })
    return {
        'year': u16(slot, 4),
        'month': slot[6],
        'day': slot[7],
        'gold': u16(slot, 26),
        'level': u16(slot, 28),
        'attr': [u16(slot, 18), u16(slot, 20), u16(slot, 22), u16(slot, 24)],
        'flag_6497': slot[6497] if len(slot) > 6497 else None,
        'npc_count': len(recs),
        'npcs': recs,
    }


def main():
    global REV
    REV = load_index()
    src = sys.argv[1] if len(sys.argv) > 1 else '/home/zy/game/eyd/SAVEDATA.DAT'
    with open(src, 'rb') as f:
        d = f.read()
    out = {
        'source': os.path.basename(src),
        'size': len(d),
        'slot_size': SLOT_SIZE,
        'slot_count': len(d) // SLOT_SIZE,
        'slots': [parse_slot(d[i * SLOT_SIZE:(i + 1) * SLOT_SIZE], i)
                  for i in range(len(d) // SLOT_SIZE)],
    }
    dst = os.path.join(ROOT, 'assets/data/save_slots.json')
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('slots=%d  -> %s' % (out['slot_count'], dst))
    for i, s in enumerate(out['slots']):
        print('  槽%d: %d年%d月%d日  金=%d 等級=%d  NPC=%d' %
              (i, s['year'], s['month'], s['day'], s['gold'], s['level'], s['npc_count']))


if __name__ == '__main__':
    main()
