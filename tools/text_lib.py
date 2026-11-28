#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
伊忍道 (KOEI, 1991, DOS) - TEXT/DIALOGUE .DAT extractor
========================================================
Decodes MSG.DAT / DMSG.DAT / SERIFU.DAT from /home/zy/game/eyd into UTF-8 text.

Everything below is derived from disassembly of MAIN.EXE (function
FUN_173a_03f8, glyph-index routine, file 0xe6d8) and byte-level checks of the
data files and of the 22 byte/glyph bitmap font STDCP12.PAT.

Reference memory / code (Ghidra address = MAIN.EXE file offset + 0x90C0):
  FUN_44fa_024a  file 0x3c12a  message display engine ('C'..'Y' jump table at
                               CS:0x698 = file 0x3C578, 23 entries)
  digit-arg parser             file 0x3c078   n = n*10 + c - '0'
  FUN_173a_03f8  file 0xe6d8    2-byte code -> font glyph index
  FUN_173a_06d6  file 0xe302    putc / ESC parameter FSM
  FUN_4d42_0036  loader; INT 21h wrappers seg 0x103b (open 0x226f, read 0x2299,
                 lseek 0x22ff)

Usage:  python3 extract_text.py [game_dir] [out_dir]
        defaults: /home/zy/game/eyd  /tmp/rea/verify
"""
import sys, os

# --------------------------------------------------------------------------
# 1. two-byte code -> font glyph index  (FUN_173a_03f8)
#
#    idx = row * 188 + col + base
#    row = (lead_byte + addend) & 0xff       (addend per block)
#    col = folded trailing byte:
#            '0'..'9' -> c-0x30   'A'..'Z' -> c-0x37   'a'..'z' -> c-0x3d
#            0x80..0xfd -> c-0x42
# --------------------------------------------------------------------------
BLOCKS = [
    # (lo, hi, addend, base)
    (0x8130, 0x826A, 0x7F, 0x000),
    (0x82A0, 0x8391, 0x7E, 0x08C),
    (0x83A0, 0x83BD, 0x7D, 0x16A),
    (0x8430, 0x854F, 0x7D, 0x1B6),
    (0x91A0, 0x91C0, 0x7D, 0x15C),
    (0x92A0, 0xAF68, 0x6E, 0x24E),
    (0xB030, 0xD8C3, 0x50, 0x17C6),
]

def code2idx(code):
    hi, lo = code >> 8, code & 0xFF
    for lo_b, hi_b, addend, base in BLOCKS:
        if lo_b <= code <= hi_b:
            row = (hi + addend) & 0xFF
            if   0x30 <= lo <= 0x39: col = lo - 0x30
            elif 0x41 <= lo <= 0x5A: col = lo - 0x37
            elif 0x61 <= lo <= 0x7A: col = lo - 0x3D
            elif 0x80 <= lo <= 0xFD: col = lo - 0x42
            else: return None
            return row * 188 + col + base
    return None

# --------------------------------------------------------------------------
# 2. font glyph order -> character
#
#    font layout:  [408 Big5 A1-A3 symbols][276 gap glyphs][5402 L1][7652 L2]
#    L1 = Big5 A440..C67E (5401 chars) with 4 glyphs removed and 5 extra
#    (unidentified) glyphs inserted at fixed slots.
#    L2 = Big5 C8A1..F9D5 (7652 chars) unchanged.
# --------------------------------------------------------------------------
def big5_defined(lo, hi):
    out = []
    for lead in range(lo >> 8, (hi >> 8) + 1):
        for tr in list(range(0x40, 0x7F)) + list(range(0xA1, 0xFF)):
            c = (lead << 8) | tr
            if c < lo or c > hi:
                continue
            try:
                ch = bytes([lead, tr]).decode('big5')
            except UnicodeDecodeError:
                continue
            if ch != '\ufffd':
                out.append(ch)
    return out

SYM  = big5_defined(0xA140, 0xA3FE)   # 408
GAP  = big5_defined(0xC6A1, 0xC7FE)   # 249
L1   = big5_defined(0xA440, 0xC67E)   # 5401
L2   = big5_defined(0xC8A1, 0xF9D5)   # 7652

X = '\u25a1'   # U+25A1 WHITE SQUARE: unidentified glyph

def build_L1_slots():
    """Rebuild the 5402-glyph L1 row of the font.
    Deletions/insertions pinned from glyph bitmaps and corpus context:
      P[1412] (耄), P[4102] (鋁), P[4818] (蟲), P[5046] (嚨) are absent from
      the font; unknown glyphs occupy slots 1845, 3729, 4615, 4892 and 5401.
    """
    G = []
    for j in range(5402):
        if j in (1845, 3729, 4615, 4892, 5401):
            G.append(X); continue
        if   j < 1412:  G.append(L1[j])
        elif j <= 1844: G.append(L1[j+1])
        elif j <= 3728: G.append(L1[j])
        elif j <= 4102: G.append(L1[j-1])
        elif j <= 4614: G.append(L1[j])
        elif j <= 4818: G.append(L1[j-1])
        elif j <= 4891: G.append(L1[j])
        elif j <= 5046: G.append(L1[j-1])
        elif j <= 5400: G.append(L1[j])
    return G

# glyph index -> character
SEQ = (SYM + [X]*276 + build_L1_slots() + L2)[:13736]

def glyph(idx):
    if idx is None or idx < 0 or idx >= len(SEQ):
        return '\u25a1'
    return SEQ[idx]

# --------------------------------------------------------------------------
# 3. record tokenizer (MSG / DMSG)
#    0x00        end of record
#    0x43..0x59  'C'..'Y' = command letter, optional decimal argument
#                (digits, ',' and ' ' belong to the argument)
#    >= 0x80     two-byte glyph code (big endian)
#    other       literal character
# --------------------------------------------------------------------------
def tokenize(buf, esc_mode=False):
    toks, i = [], 0
    while i < len(buf) and buf[i] != 0:
        b = buf[i]
        if esc_mode and b == 0x1B and i + 1 < len(buf):
            if buf[i+1] == 0x43 and i + 3 < len(buf):      # ESC 'C' nn mm
                toks.append(('esc', buf[i:i+4].hex()))
                i += 4
            else:                                         # ESC 'K' / ESC 'G'
                toks.append(('esc', buf[i:i+2].hex()))
                i += 2
            continue
        if esc_mode and b == 0x25 and i + 1 < len(buf) and buf[i+1] in (0x73, 0x64):
            toks.append(('fmt', '%'+chr(buf[i+1])))
            i += 2
            continue
        if 0x43 <= b <= 0x59:
            cmd, i = chr(b), i + 1
            arg = ''
            while i < len(buf) and (0x30 <= buf[i] <= 0x39 or buf[i] in (0x2C, 0x20)):
                arg += chr(buf[i]); i += 1
            toks.append(('cmd', cmd + arg.strip()))
            continue
        if b >= 0x80 and i + 1 < len(buf):
            toks.append(('code', (b << 8) | buf[i+1]))
            i += 2
            continue
        toks.append(('chr', chr(b)))
        i += 1
    return toks

def is_binary(buf):
    """True for embedded non-text chunks (bitmap blobs found at the tail of
    SERIFU.DAT): they contain byte pairs outside every code block."""
    i = 0
    while i < len(buf):
        b = buf[i]
        if b == 0x1B:
            i += 4 if (i + 1 < len(buf) and buf[i+1] == 0x43) else 2
            continue
        if b >= 0x80:
            if i + 1 >= len(buf) or code2idx((b << 8) | buf[i+1]) is None:
                return True
            i += 2
            continue
        if b < 0x20 and b != 0x0A:
            return True
        i += 1
    return False

def render(buf, esc_mode=False):
    out = []
    for t, v in tokenize(buf, esc_mode):
        if   t == 'code': out.append(glyph(code2idx(v)))
        elif t == 'cmd':  out.append('[' + v + ']')
        elif t == 'esc':  out.append('{ESC:'+v+'}')
        elif t == 'fmt':  out.append('{NAME}')
        else:             out.append(v)
    return ''.join(out).strip().replace('\n', '{LF}')

# --------------------------------------------------------------------------
# 4. file walkers
# --------------------------------------------------------------------------
def walk_msg(data):
    """MSG.DAT: 256-byte aligned pages, each with a u16 LE offset table whose
    first word doubles as the table size in bytes (entries = size/2,
    entry[0] == size == offset of first record).  Offsets are page relative.
    Records are NUL terminated.  Padding 0x30 ('0') up to the next 256 bound.
    Yields (absolute_offset, raw_bytes)."""
    pos = 0
    while pos + 2 <= len(data):
        n = int.from_bytes(data[pos:pos+2], 'little') // 2
        if n < 1 or pos + 2*n > len(data):
            break
        ents = [int.from_bytes(data[pos+2*i:pos+2*i+2], 'little') for i in range(n)]
        for i in range(n):
            a = pos + ents[i]
            b = a
            while b < len(data) and data[b] != 0:
                b += 1
            yield a, data[a:b]
        end = pos + ents[-1]
        while end < len(data) and data[end] != 0:
            end += 1
        pos = (end + 1 + 255) & ~255

def walk_dmsg(data):
    """DMSG.DAT: one u16 LE offset table with the same convention
    (first word = table size in bytes == offset of first string), followed by
    NUL terminated records.  No 256-byte alignment."""
    n = int.from_bytes(data[0:2], 'little') // 2
    ents = [int.from_bytes(data[2*i:2*i+2], 'little') for i in range(n)]
    for i in range(n):
        a = ents[i]
        b = a
        while b < len(data) and data[b] != 0:
            b += 1
        yield a, data[a:b]

def walk_serifu(data):
    """SERIFU.DAT: no index table; sequential NUL terminated printf format
    strings carrying ESC control sequences (ESC 'C' 6 01 = attribute on around
    a %s name insert, ESC 'C' 7 01 = attribute off, ESC 'K' ESC 'G' = end of
    speech)."""
    start = 0
    for i, b in enumerate(data):
        if b == 0:
            yield start, data[start:i]
            start = i + 1
    if start < len(data):
        yield start, data[start:]

# --------------------------------------------------------------------------
def main():
    gdir = sys.argv[1] if len(sys.argv) > 1 else '/home/zy/game/eyd'
    odir = sys.argv[2] if len(sys.argv) > 2 else '/tmp/rea/verify'
    os.makedirs(odir, exist_ok=True)

    with open(os.path.join(gdir, 'MSG.DAT'), 'rb') as f:
        msg = f.read()
    with open(os.path.join(gdir, 'DMSG.DAT'), 'rb') as f:
        dmsg = f.read()
    with open(os.path.join(gdir, 'SERIFU.DAT'), 'rb') as f:
        serifu = f.read()

    with open(os.path.join(odir, 'MSG.txt'), 'w', encoding='utf-8') as f:
        for i, (off, raw) in enumerate(walk_msg(msg)):
            f.write('%04X\t%06X\t%s\n' % (i, off, render(raw)))

    with open(os.path.join(odir, 'DMSG.txt'), 'w', encoding='utf-8') as f:
        for i, (off, raw) in enumerate(walk_dmsg(dmsg)):
            f.write('%04X\t%06X\t%s\n' % (i, off, render(raw)))

    with open(os.path.join(odir, 'SERIFU.txt'), 'w', encoding='utf-8') as f:
        for i, (off, raw) in enumerate(walk_serifu(serifu)):
            if is_binary(raw):
                f.write('%04X\t%06X\t[binary len=%d: %s]\n' %
                        (i, off, len(raw), raw[:24].hex()))
            else:
                f.write('%04X\t%06X\t%s\n' % (i, off, render(raw, esc_mode=True)))

    print('MSG    : %d records -> %s' % (sum(1 for _ in walk_msg(msg)),
                                         os.path.join(odir, 'MSG.txt')))
    print('DMSG   : %d records -> %s' % (sum(1 for _ in walk_dmsg(dmsg)),
                                         os.path.join(odir, 'DMSG.txt')))
    print('SERIFU : %d strings -> %s' % (sum(1 for _ in walk_serifu(serifu)),
                                         os.path.join(odir, 'SERIFU.txt')))

if __name__ == '__main__':
    main()
