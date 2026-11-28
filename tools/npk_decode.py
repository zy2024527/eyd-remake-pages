#!/usr/bin/env python3
"""Decoder for KOEI .NPK images (伊忍道 / 1991 KOEI engine, DOS).

Format (verified against MAIN.EXE FUN_1000_0000 @ file offset 0x6F40):

  header : u16le width (pixels, 1..640), u16le height (pixels, 1..200)
  body   : token stream

The decoder draws into a 640x200 EGA/VGA planar framebuffer.  Screen layout:
  * one "unit" = 4 pixels, 3 bitplanes x 4 bits  (8 colours)
  * 160 units per screen row  (640 px / 4)
  * row stride = 160 units

Tokens (1 byte):
  0tttllll  (bit7=0)                     literal:  count = ((t>>4)&7)+1 units
              next byte b:  plane0 nibble = b&0xf
                            plane2 nibble = b>>4
                            plane1 nibble = t&0xf
  10ddllll  (bit7=1,bit6=0)              copy:     dist = ((t&0x30)>>4)+1 units
  11ddllll  (bit7=1,bit6=1)              copy:     dist = ((t&0x30)+0x10)*10 units
                                               (= 1..4 screen rows)
              count = (t&0xf)+1 units in both copy cases
"""
import sys, struct

SCREEN_UNITS = 160          # units per screen row (640 pixels / 4)

def decode(data, off=0):
    w = struct.unpack_from('<H', data, off)[0]
    h = struct.unpack_from('<H', data, off + 2)[0]
    if not (1 <= w <= 640 and 1 <= h <= 200):
        raise ValueError('bad header %dx%d' % (w, h))
    pos = off + 4
    upr = (w + 3) >> 2                      # units per image row
    canvas = [[(0, 0, 0)] * SCREEN_UNITS for _ in range(h)]
    di = 0                                  # cursor in units
    for y in range(h):
        row_start = di
        remaining = upr
        while remaining > 0:
            t = data[pos]; pos += 1
            if t & 0x80 == 0:               # literal (RLE repeat of one unit)
                b = data[pos]; pos += 1
                count = ((t >> 4) & 7) + 1
                unit = (b & 0x0f, t & 0x0f, b >> 4)   # plane0, plane1, plane2
                for _ in range(count):
                    canvas[di // SCREEN_UNITS][di % SCREEN_UNITS] = unit
                    di += 1
            else:                           # back reference (LZ77)
                if t & 0x40 == 0:
                    dist = ((t & 0x30) >> 4) + 1
                else:
                    dist = ((t & 0x30) + 0x10) * 10
                count = (t & 0xf) + 1
                for _ in range(count):
                    canvas[di // SCREEN_UNITS][di % SCREEN_UNITS] = \
                        canvas[(di - dist) // SCREEN_UNITS][(di - dist) % SCREEN_UNITS]
                    di += 1
            remaining -= count
        di = row_start + SCREEN_UNITS
    return w, h, canvas, pos

def to_pixels(w, h, canvas):
    """3 bitplanes x 4 bits -> w x h palette indices (0..7)."""
    px = [[0] * w for _ in range(h)]
    for y in range(h):
        for xu in range((w + 3) >> 2):
            n0, n1, n2 = canvas[y][xu]
            for p in range(4):
                x = xu * 4 + p
                if x >= w:
                    break
                bit = 3 - p                     # MSB = leftmost pixel
                px[y][x] = (((n0 >> bit) & 1) |
                            (((n1 >> bit) & 1) << 1) |
                            (((n2 >> bit) & 1) << 2))
    return px

# default EGA-ish palette guess; index order is arbitrary colour 0..7
PALETTE = [(0,0,0),(85,85,255),(85,255,85),(85,255,255),(255,85,85),(255,85,255),(255,255,85),(255,255,255)]   # 实机调色板:黑 + 7 亮色(EGA 索引 0 与 8-15);由 DOSBox-X 实机截图对配验证

def write_png(px, w, h, path, palette=PALETTE, scale=2):
    from PIL import Image
    im = Image.new('RGB', (w, h))
    put = im.putdata
    data = [palette[v & 7] for row in px for v in row]
    put(data)
    if scale != 1:
        im = im.resize((w * scale, h * scale), Image.NEAREST)
    im.save(path)

if __name__ == '__main__':
    src = sys.argv[1]
    out = sys.argv[2]
    data = open(src, 'rb').read()
    w, h, canvas, end = decode(data)
    px = to_pixels(w, h, canvas)
    write_png(px, w, h, out)
    print('%s: %dx%d, consumed %d of %d bytes' % (src, w, h, end, len(data)))
