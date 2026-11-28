#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""提取全部文本资源 → assets/text/

  msg.json / dmsg.json / serifu.json   结构化条目(供 JS 引擎直接加载)
  msg.txt  / dmsg.txt  / serifu.txt    人读版
  youjutu.json                         YOUJUTU.DAT 原始记录(语义待补)

编码:自定义两字节码 → 字模下标 → Big5(经 7 码段映射),见 docs/formats-findings.md §2.1。
用法: python3 extract_text.py [游戏目录] [assets 目录]
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import text_lib as T

GAME = sys.argv[1] if len(sys.argv) > 1 else '/home/zy/game/eyd'
ASSETS = sys.argv[2] if len(sys.argv) > 2 else \
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets')
OUT = os.path.join(ASSETS, 'text')
os.makedirs(OUT, exist_ok=True)

def rd(n):
    return open(os.path.join(GAME, n), 'rb').read()

def dump(name, entries):
    """entries: list of (index, offset, text)"""
    obj = {'encoding': 'big5(自定义两字节码→字模下标,见 docs/formats-findings.md §2.1)',
           'source': name, 'count': len(entries),
           'entries': [{'index': i, 'offset': off, 'text': t} for i, off, t in entries]}
    with open(os.path.join(OUT, name.lower().replace('.dat', '') + '.json'), 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, name.lower().replace('.dat', '') + '.txt'), 'w', encoding='utf-8') as f:
        for i, off, t in entries:
            f.write('%04X\t%06X\t%s\n' % (i, off, t))
    print('%-11s %5d 条' % (name, len(entries)))
    return obj

msg = rd('MSG.DAT'); dmsg = rd('DMSG.DAT'); serifu = rd('SERIFU.DAT')
dump('MSG.DAT',    [(i, off, T.render(raw)) for i, (off, raw) in enumerate(T.walk_msg(msg))])
dump('DMSG.DAT',   [(i, off, T.render(raw)) for i, (off, raw) in enumerate(T.walk_dmsg(dmsg))])
sf = [(i, off, T.render(raw, esc_mode=not T.is_binary(raw)))
      for i, (off, raw) in enumerate(T.walk_serifu(serifu))]
obj = dump('SERIFU.DAT', sf)
# SERIFU 无索引、NUL 填充多:空记录只计数不入表
nonempty = [e for e in obj['entries'] if e['text'] not in ('', '[G]')]
obj['entries'] = nonempty
obj['count'] = len(nonempty)
obj['empty_records'] = len(sf) - len(nonempty)
with open(os.path.join(OUT, 'serifu.json'), 'w', encoding='utf-8') as f:
    json.dump(obj, f, ensure_ascii=False, indent=1)
print('SERIFU.DAT   过滤空记录后 %d 条(空 %d)' % (len(nonempty), len(sf) - len(nonempty)))

# YOUJUTU.DAT:结构未破解(语义待补),原样归档记录
yu = rd('YOUJUTU.DAT')
obj = {'source': 'YOUJUTU.DAT', 'size': len(yu), 'status': '结构未破解(docs/formats-findings.md §4)',
       'head_hex': yu[:64].hex(), 'records_guess': 'TODO'}
with open(os.path.join(OUT, 'youjutu.json'), 'w', encoding='utf-8') as f:
    json.dump(obj, f, ensure_ascii=False, indent=1)
print('YOUJUTU.DAT  原样归档(%d B)' % len(yu))
