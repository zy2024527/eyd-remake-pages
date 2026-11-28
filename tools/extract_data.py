#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""提取地图/剧本/存档类数据 → assets/data/,音频占位 → assets/audio/

  nihonmap.json    443 x 64B(6B 位打包头 + 56B 负载)
  danjon.json      18 条偏移表记录(count + u16 end-offsets + 子块)
  cim_records.json KPDATA(48x83B)/KJDATA(500x8B)/SSDATA(258x4B)
  savedata.json    SAVEDATA.DAT(3 x 6507B 槽;SDATA.CIM == 槽0)
  raw_info.txt     未破解文件头信息

用法: python3 extract_data.py [游戏目录] [assets 目录]
"""
import os, sys, json, struct, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

GAME = sys.argv[1] if len(sys.argv) > 1 else '/home/zy/game/eyd'
ASSETS = sys.argv[2] if len(sys.argv) > 2 else \
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets')
DATA = os.path.join(ASSETS, 'data')
AUDIO = os.path.join(ASSETS, 'audio')
os.makedirs(DATA, exist_ok=True)
os.makedirs(AUDIO, exist_ok=True)

def rd(n):
    return open(os.path.join(GAME, n), 'rb').read()

def save(name, obj):
    with open(os.path.join(DATA, name), 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    print('%-16s ok' % name)

# ---- NIHONMAP.DAT: 443 x 64B ------------------------------------------
d = rd('NIHONMAP.DAT')
recs = []
for i in range(len(d) // 64):
    rec = d[i*64:(i+1)*64]; b = rec[:6]
    hdr = [(b[0]<<1)|(b[1]>>7), ((b[1]&0x7f)<<2)|(b[2]>>6),
           ((b[2]&0x3f)<<4)|(b[3]>>4), ((b[3]&0x0f)<<6)|(b[4]>>2)]
    recs.append({'id': i+1, 'hdr15': hdr, 'payload_hex': rec[6:].hex()})
save('nihonmap.json', {'source': 'NIHONMAP.DAT', 'record_size': 64, 'count': len(recs),
                       'status': '字段语义待补(docs/formats-findings.md §2.3)', 'records': recs})

# ---- DANJON.DAT: 18 条记录 --------------------------------------------
d = rd('DANJON.DAT')
offs = list(struct.unpack('<18H', d[:36])) + [len(d)]
recs = []
for r in range(18):
    rec = d[offs[r]:offs[r+1]]
    n = rec[0]
    ends = list(struct.unpack('<%dH' % n, rec[1:1+2*n])) if n else []
    recs.append({'id': r, 'offset': offs[r], 'count': n, 'sub_end_offsets': ends,
                 'tail_hex': rec[1+2*n:1+2*n+64].hex()})
save('danjon.json', {'source': 'DANJON.DAT', 'count': 18,
                     'status': '子块负载未破解(§4)', 'records': recs})

# ---- CIM 记录 ----------------------------------------------------------
kp = rd('KPDATA.CIM'); kj = rd('KJDATA.CIM'); ss = rd('SSDATA.CIM')
save('cim_records.json', {
    'KPDATA': {'rec_size': 83, 'count': len(kp)//83,
               'records': [{'u16': struct.unpack('<H', kp[i*83:i*83+2])[0],
                            'b2': kp[i*83+2], 'b3_10_hex': kp[i*83+3:i*83+11].hex(),
                            'b11_82_hex': kp[i*83+11:(i+1)*83].hex()}
                           for i in range(len(kp)//83)]},
    'KJDATA': {'rec_size': 8, 'count': len(kj)//8,
               'records': [kj[i*8:(i+1)*8].hex() for i in range(len(kj)//8)]},
    'SSDATA': {'rec_size': 4, 'count': len(ss)//4,
               'records': [ss[i*4:(i+1)*4].hex() for i in range(len(ss)//4)]},
    'status': '字段语义待补(§2.4)'})

# ---- 存档 --------------------------------------------------------------
sv = rd('SAVEDATA.DAT'); sd = rd('SDATA.CIM')
slots = [sv[i*6507:(i+1)*6507].hex() for i in range(len(sv)//6507)]
save('savedata.json', {'source': 'SAVEDATA.DAT', 'slot_size': 6507,
                       'slot_count': len(slots),
                       'sdata_cim_equals_slot0': sd == sv[:6507],
                       'slots_hex': slots})

# ---- 未破解文件信息 ----------------------------------------------------
out = []
for n in ('PLAY.PUT', 'LCMEMO.TAB', 'MACHI.DAT', 'HEXMAP.DAT', 'RJDATA.CIM', 'YUUGRP.DAT'):
    p = os.path.join(GAME, n)
    if os.path.exists(p):
        b = open(p, 'rb').read()
        out.append('%-12s size=%6d head: %s' % (n, len(b), b[:32].hex(' ')))
for n in ('MUSIC.CIM', 'ENDLOAD.CIM'):
    out.append('%-12s MISSING(文件名表有引用但磁盘缺失)' % n)
with open(os.path.join(DATA, 'raw_info.txt'), 'w') as f:
    f.write('\n'.join(out) + '\n')
print('raw_info.txt  ok')

# ---- 音频(占位) -------------------------------------------------------
with open(os.path.join(AUDIO, 'README.md'), 'w') as f:
    f.write('# 音频资源\n\n'
            '- `MUSIC.CIM`:文件名表引用但磁盘缺失(该发行版无音乐文件)\n'
            '- `FMDRV.COM`:FM 音源驱动(4944B),实际音乐数据缺失\n'
            '- 结论:本重制版音频为占位,如后续从他处补到 MUSIC.CIM 再行提取\n')
print('audio/README.md  ok(MUSIC.CIM 缺失,占位)')
