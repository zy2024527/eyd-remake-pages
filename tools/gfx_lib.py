#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
伊忍道 (KOEI 1991, DOS) — binary graphics/data format decoders.
Reads game files read-only from GAME_DIR (default /home/zy/game/eyd) and writes
PNGs / dumps to OUT_DIR (default /tmp/rea/verify).

Verified core formats:
  * 108-byte "sheet slot":  24x12 px, 8-color EGA planar, planes SEQUENTIAL,
    order [P0][P2][P1] -> color index bit0=plane0, bit1=plane2, bit2=plane1
    (12 rows x 3 bytes/plane x 3 planes).
  * 192-byte sprite slot:   32x16 px, same plane-sequential layout.
  * byte-interleaved sprite (lib blit FUN_103b_1172): per byte-column the 3
    plane bytes follow each other [P0][P2][P1], e.g. KAOGRP 64x40, CARDGRP 40x24.

Usage:
  python3 decode_eyd.py            # render everything
  python3 decode_eyd.py MAPGRP     # render one target
"""
import os, struct, sys

GAME_DIR = os.environ.get('GAME_DIR', '/home/zy/game/eyd')
OUT_DIR  = os.environ.get('OUT_DIR',  '/home/zy/game/eyd-remake/assets/gfx/dat')

PAL = [(0,0,0),(85,85,255),(85,255,85),(85,255,255),(255,85,85),(255,85,255),(255,255,85),(255,255,255)]   # 实机调色板:黑 + 7 亮色(EGA 索引 0 与 8-15);由 DOSBox-X 实机截图对配验证   # EGA 2-bit-per-plane 8-color subset
ORDER = (0, 2, 1)   # plane order in file: P0, P2, P1 -> palette bit positions

def rd(name):
    with open(os.path.join(GAME_DIR, name), 'rb') as f:
        return f.read()

def save_png(px, w, h, path, scale=1):
    from PIL import Image
    im = Image.new('RGB', (w, h))
    im.putdata([PAL[v & 7] for v in px])
    if scale != 1:
        im = im.resize((w*scale, h*scale), Image.NEAREST)
    im.save(path)

# ---------------------------------------------------------------- primitives
def decode_planar_seq(chunk, w, h, order=ORDER):
    """Planes stored one after another: [P0 plane][P2 plane][P1 plane].
    Each plane is h rows x ceil(w/8) bytes, MSB = leftmost pixel."""
    bpr = (w + 7) // 8
    px = [0]*(w*h)
    for y in range(h):
        for bi in range(bpr):
            bs = [chunk[p*h*bpr + y*bpr + bi] for p in (0, 1, 2)]
            for x in range(8):
                X = bi*8 + x
                if X >= w: break
                v = 0
                for p_i in range(3):
                    v |= ((bs[p_i] >> (7-x)) & 1) << order[p_i]
                px[y*w + X] = v
    return px

def decode_planar_byteint(chunk, w, h, order=ORDER):
    """Interleaved sprite (library blitter FUN_103b_1172 / KAOGRP / CARDGRP):
    for every byte-column and row the three plane bytes are adjacent,
    order P0,P2,P1."""
    bpr = (w + 7) // 8
    px = [0]*(w*h)
    for y in range(h):
        for bi in range(bpr):
            bs = [chunk[(y*bpr + bi)*3 + p] for p in range(3)]
            for x in range(8):
                X = bi*8 + x
                if X >= w: break
                v = 0
                for p_i in range(3):
                    v |= ((bs[p_i] >> (7-x)) & 1) << order[p_i]
                px[y*w + X] = v
    return px

def montage(tiles, cols, path, scale=2, gap=2):
    from PIL import Image
    if not tiles: return
    w = max(t[1] for t in tiles); h = max(t[2] for t in tiles)
    rows = (len(tiles) + cols - 1)//cols
    im = Image.new('RGB', (cols*(w+gap)*scale, rows*(h+gap)*scale), (60,60,60))
    for i, (px, tw, th) in enumerate(tiles):
        t = Image.new('RGB', (tw, th)); t.putdata([PAL[v & 7] for v in px])
        im.paste(t.resize((tw*scale, th*scale), Image.NEAREST),
                 ((i % cols)*(w+gap)*scale, (i//cols)*(h+gap)*scale))
    im.save(path)

# ------------------------------------------------------------------- targets
def f_mapgrp():
    """MAPGRP.DAT: 150 slots x 108 B = 24x12 planar tiles."""
    d = rd('MAPGRP.DAT')
    tiles = [(decode_planar_seq(d[i*108:(i+1)*108], 24, 12), 24, 12)
             for i in range(len(d)//108)]
    montage(tiles, 15, os.path.join(OUT_DIR, 'DEC_MAPGRP.png'), scale=3)
    return len(d)//108, '24x12 planar tiles'

def f_dangrp():
    """DANGRP.DAT: 8 records x 0x114c (4428) B = 41 tiles of 108 B each."""
    d = rd('DANGRP.DAT')
    tiles = [(decode_planar_seq(d[i*108:(i+1)*108], 24, 12), 24, 12)
             for i in range(len(d)//108)]
    montage(tiles, 41, os.path.join(OUT_DIR, 'DEC_DANGRP.png'), scale=3)
    return len(d)//4428, 'records x 41 x 24x12 planar tiles'

def f_sengrp(name, out):
    """SENGRP[ABCJ].DAT: records = N in {6,9} frames; frame = 2 x 108 B tiles
    (24x24 px figure). File = raw sequence of 108 B chunks (loader may pick
    record ranges via code-side tables)."""
    d = rd(name)
    tiles = [(decode_planar_seq(d[i*108:(i+1)*108], 24, 12), 24, 12)
             for i in range(len(d)//108)]
    montage(tiles, 40, os.path.join(OUT_DIR, out), scale=3)
    return len(d)//108, '108 B tiles (2 per 24x24 frame)'

def f_kaogrp():
    """KAOGRP.DAT: 14 records x 960 B = 64x40 px byte-interleaved faces."""
    d = rd('KAOGRP.DAT')
    tiles = [(decode_planar_byteint(d[i*960:(i+1)*960], 64, 40), 64, 40)
             for i in range(len(d)//960)]
    montage(tiles, 7, os.path.join(OUT_DIR, 'DEC_KAOGRP.png'), scale=2)
    return len(d)//960, '64x40 byte-interleaved faces'

def f_cardgrp():
    """CARDGRP.DAT: 31 cards x 360 B = 40x24 px byte-interleaved."""
    d = rd('CARDGRP.DAT')
    tiles = [(decode_planar_byteint(d[i*360:(i+1)*360], 40, 24), 40, 24)
             for i in range(len(d)//360)]
    montage(tiles, 8, os.path.join(OUT_DIR, 'DEC_CARDGRP.png'), scale=2)
    return len(d)//360, '40x24 byte-interleaved cards'

def f_charagrp():
    """CHARAGRP.DAT: 21 records x 1152 B.
    record = 8 x 108 B 24x12 tiles (rendered 4x2 grid: 4 sprites of 24x24,
    sprite k = tile k over tile k+4) + 288 B tail (format OPEN)."""
    d = rd('CHARAGRP.DAT')
    n = len(d)//1152
    for i in range(n):
        rec = d[i*1152:(i+1)*1152]
        tiles = [(decode_planar_seq(rec[k*108:(k+1)*108], 24, 12), 24, 12) for k in range(8)]
        # 4x2 composition: columns = frames
        from PIL import Image
        im = Image.new('RGB', (4*24*3, 2*12*3), (60,60,60))
        for k in range(8):
            t = Image.new('RGB', (24,12)); t.putdata([PAL[v] for v in tiles[k][0]])
            im.paste(t.resize((72,36), Image.NEAREST), ((k % 4)*72, (k//4)*36))
        im.save(os.path.join(OUT_DIR, 'DEC_CHARAGRP_rec%02d.png' % i))
    return n, '8 tiles + 288 B tail (tail = OPEN)'

def f_dkazari():
    """DKAZARI.DAT: 92 records x 144 B = 108 B tile (24x12 planar) + 36 B aux
    (probably a 24x12 1bpp mask; decoded below for inspection)."""
    d = rd('DKAZARI.DAT')
    tiles = [(decode_planar_seq(d[i*144:i*144+108], 24, 12), 24, 12) for i in range(len(d)//144)]
    montage(tiles, 12, os.path.join(OUT_DIR, 'DEC_DKAZARI_tiles.png'), scale=3)
    # aux as 24x12 1bpp mask, MSB-first, 3 bytes/row
    masks = []
    for i in range(len(d)//144):
        m = d[i*144+108:i*144+144]
        px = []
        for y in range(12):
            for bi in range(3):
                b = m[y*3+bi]
                for x in range(8):
                    px.append(((b >> (7-x)) & 1) * 7)
        masks.append((px, 24, 12))
    montage(masks, 12, os.path.join(OUT_DIR, 'DEC_DKAZARI_masks_1bpp.png'), scale=3)
    return len(d)//144, '24x12 tile + 36 B aux'

def f_hexgrp():
    """HEXGRP.DAT: 42 x 192 B sprites (32x16 planar) + 2816 B tail (OPEN)."""
    d = rd('HEXGRP.DAT')
    tiles = [(decode_planar_seq(d[i*192:(i+1)*192], 32, 16), 32, 16) for i in range(42)]
    montage(tiles, 8, os.path.join(OUT_DIR, 'DEC_HEXGRP.png'), scale=3)
    return 42, '32x16 sprites + 2816 B tail'

def f_yuugrp():
    """YUUGRP.DAT: 31 x 192 B slots (loader FUN_103b_186c = 192 B sheet slot).
    In this build slots 0..26 are 0xF6 filler; 27..30 hold high-entropy data of
    unknown encoding (OPEN)."""
    d = rd('YUUGRP.DAT')
    tiles = []
    for i in range(len(d)//192):
        sl = d[i*192:(i+1)*192]
        if all(b == 0xF6 for b in sl): continue
        tiles.append((decode_planar_seq(sl, 32, 16), 32, 16))
    if tiles:
        montage(tiles, 4, os.path.join(OUT_DIR, 'DEC_YUUGRP_192seq.png'), scale=3)
    return len(d)//192, '192 B slots; mostly 0xF6 filler, 4 blocks OPEN'

def f_nihonmap():
    """NIHONMAP.DAT: 443 records x 64 B. Loader (fo 0x3eb70) reads 6 B header
    + 56 B payload for record id-1; header = 4 packed 15-bit values
    (15-bit big-endian-ish packing: v0=(b0<<1)|(b1>>7), v1=((b1&0x7f)<<2)|(b2>>6), ...)."""
    d = rd('NIHONMAP.DAT')
    n = len(d)//64
    lines = []
    for i in range(min(n, 20)):
        rec = d[i*64:(i+1)*64]
        b = rec[:6]
        v0 = (b[0] << 1) | (b[1] >> 7)
        v1 = ((b[1] & 0x7f) << 2) | (b[2] >> 6)
        v2 = ((b[2] & 0x3f) << 4) | (b[3] >> 4)
        v3 = ((b[3] & 0x0f) << 6) | (b[4] >> 2)
        lines.append('rec %3d: v=%d,%d,%d,%d  payload[0:16]=%s' %
                     (i, v0, v1, v2, v3, rec[6:22].hex()))
    with open(os.path.join(OUT_DIR, 'DEC_NIHONMAP.txt'), 'w') as f:
        f.write('\n'.join(lines))
    return n, '6 B bitpacked header + 56 B payload (+2 pad?)'

def f_danjon():
    """DANJON.DAT: 18 records via u16 LE offset table at file offset 0.
    record = u8 count N, N u16 LE end-offsets (relative to record start),
    then N sub-blocks and a tail. Sub-block payload format OPEN
    (a matching RLE codec exists in code at fo 0x40848: u16 in_size,
     token>=0x80 -> literal (t-0x80); else run: value=t, count=next byte)."""
    d = rd('DANJON.DAT')
    offs = list(struct.unpack('<18H', d[:36])) + [len(d)]
    lines = []
    for r in range(18):
        s, e = offs[r], offs[r+1]
        rec = d[s:e]
        N = rec[0]
        ends = struct.unpack('<%dH' % N, rec[1:1+2*N])
        lines.append('rec %2d: span=%5d N=%d ends=%s head=%s' %
                     (r, e-s, N, list(ends), rec[1+2*N:1+2*N+16].hex()))
    with open(os.path.join(OUT_DIR, 'DEC_DANJON.txt'), 'w') as f:
        f.write('\n'.join(lines))
    return 18, 'u16 offset table + count/end-offset sub-block records (semantics OPEN)'

def f_kj_kp_ss():
    """KPDATA.CIM: 48 x 83 B. Loader (fo 0x3e548): lseek(0x53*rec), read 83 B:
    rec+0 u16 -> var 0xdcd2; rec+3..10 (8 B) -> array 0xc310; rec+11..82 (72 B)
    -> array 0xe1e8.  KJDATA.CIM: 500 x 8 B rows; read base = 8*u16(rec+0),
    count = byte(rec+2).  SSDATA.CIM: 250 x 4 B rows."""
    kp = rd('KPDATA.CIM')
    out = []
    for i in range(len(kp)//83):
        rec = kp[i*83:(i+1)*83]
        a = struct.unpack('<H', rec[0:2])[0]
        out.append('KP %2d: u16=%5d b2=%3d  b3_10=%s  b11_82[0:12]=%s' %
                   (i, a, rec[2], rec[3:11].hex(), rec[11:23].hex()))
    kj = rd('KJDATA.CIM')
    for i in range(len(kj)//8):
        rec = kj[i*8:(i+1)*8]
        out.append('KJ %3d: %s' % (i, rec.hex(' ')))
    ss = rd('SSDATA.CIM')
    for i in range(len(ss)//4):
        out.append('SS %3d: %s' % (i, ss[i*4:(i+1)*4].hex(' ')))
    with open(os.path.join(OUT_DIR, 'DEC_CIM_records.txt'), 'w') as f:
        f.write('\n'.join(out))
    return (len(kp)//83, len(kj)//8, len(ss)//4), 'KPDATA 48x83, KJDATA 500x8, SSDATA 250x4'

def f_raw_dumps():
    """Files consumed raw or not yet cracked: dump sizes + first bytes."""
    names = ['YOUJUTU.DAT', 'MACHI.DAT', 'HEXMAP.DAT', 'RJDATA.CIM', 'SDATA.CIM',
             'ENDLOAD.CIM', 'PLAY.PUT', 'SAVEDATA.DAT', 'KOEI.NPK', 'GRAPH.NPK',
             'SWAKUGRP.NPK', 'MWAKUGRP.NPK', 'C1993.NPK']
    out = []
    for n in names:
        p = os.path.join(GAME_DIR, n)
        if not os.path.exists(p):
            out.append('%-14s MISSING' % n); continue
        d = open(p, 'rb').read()
        out.append('%-14s size=%6d  head: %s' % (n, len(d), d[:24].hex(' ')))
    out.append('')
    out.append('SDATA.CIM == SAVEDATA.DAT slot? ' +
               str(rd('SDATA.CIM') == rd('SAVEDATA.DAT')[:6507]))
    out.append('SAVEDATA.DAT = %d x 6507 slots' % (os.path.getsize(os.path.join(GAME_DIR,'SAVEDATA.DAT'))//6507))
    with open(os.path.join(OUT_DIR, 'DEC_raw_info.txt'), 'w') as f:
        f.write('\n'.join(out))
    return len(names), 'info dump'

TARGETS = {
    'MAPGRP': f_mapgrp, 'DANGRP': f_dangrp,
    'SENGRPA': lambda: f_sengrp('SENGRPA.DAT', 'DEC_SENGRPA.png'),
    'SENGRPB': lambda: f_sengrp('SENGRPB.DAT', 'DEC_SENGRPB.png'),
    'SENGRPC': lambda: f_sengrp('SENGRPC.DAT', 'DEC_SENGRPC.png'),
    'SENGRPJ': lambda: f_sengrp('SENGRPJ.DAT', 'DEC_SENGRPJ.png'),
    'KAOGRP': f_kaogrp, 'CARDGRP': f_cardgrp, 'CHARAGRP': f_charagrp,
    'DKAZARI': f_dkazari, 'HEXGRP': f_hexgrp, 'YUUGRP': f_yuugrp,
    'NIHONMAP': f_nihonmap, 'DANJON': f_danjon, 'CIM': f_kj_kp_ss,
    'RAW': f_raw_dumps,
}

def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    sel = sys.argv[1:] or list(TARGETS)
    for k in sel:
        n, desc = TARGETS[k]()
        print('%-9s -> %s  (%s)' % (k, n, desc))

if __name__ == '__main__':
    main()
