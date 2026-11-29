#!/usr/bin/env python3
"""Render-check for docs/danjon-render.md (EYD dungeon screen composition theory).

Composes the 15x13 half-cell (quadrant) view window for DANJON record 0, floor 0,
per the disassembly theory:
  * half-cell (hx,hy) -> cell (hx>>1, hy>>1); quadrant q = (hy&1)*2 + (hx&1)
  * tile id = terrain_attr[grid[cy*W+cx]][q]        (FUN_48c9_01d0, fo 0x3FDA0)
  * out-of-range cells -> blank (zero) tile          (code 0x45 path)
  * e3 overlay objects at half-cell coords draw over the tile
    (FUN_48c9_00dc fo 0x3FCBC / FUN_48c9_0002 fo 0x3FBD2)
  * tiles 24x12 px, 3 planes x (12 rows x 3 bytes), DANGRP bank per EXE 0x81D8
    (FUN_103b_1c6f fo 0x8F5F)
Window centered on player half-cell (start_x,start_y): origin (x-7, y-6).
Outputs (3x nearest zoom per requirement):
  /tmp/eydrun/render_check_rec0_f0_3x.png   view window 360x156 -> 1080x468
  /tmp/eydrun/render_check_rec0_f0_1x.png   view window 1x (debug)
  /tmp/eydrun/render_check_screen_3x.png    640x200 screen mock, window at (256,16)
"""
import json
import os
import sys

sys.path.insert(0, '/home/zy/game/eyd-remake/tools')
from gfx_lib import rd, save_png, decode_planar_seq  # noqa: E402

# ---- geometry constants from disassembly -------------------------------
WIN_COLS, WIN_ROWS = 15, 13      # window grid (half-cells), FUN_48c9_01d0
TILE_W, TILE_H = 24, 12          # one half-cell tile, FUN_103b_1c6f
TILE_BYTES = 108
BANK_SIZE = 0x114c               # 41 tiles x 108, FUN_48c9_0b34
DANGRP_TILES = 41
SCREEN_X0 = 32                  # blit x0 = 4 bytes * 8px (FUN_48c9_0392 init, fo 0x3FFB2)
SCREEN_Y0 = 16                  # blit y0 = 16 lines (same init)
REC = 0
FLOOR = 0

BASE_PLUS_ONE = os.environ.get('BASE_PLUS_ONE', '0') == '1'   # tile = attr+1 variant
GRID_MODE = os.environ.get('GRID_MODE', 'yx')                 # 'yx' = grid[cy*W+cx]
SHOW_OVERLAY = os.environ.get('SHOW_OVERLAY', '1') == '1'

dj = json.load(open('/home/zy/game/eyd-remake/assets/data/danjon.json'))
rec = dj['records'][REC]
flo = rec['subblocks'][FLOOR]
W, H = rec['width'], rec['height']
grid = flo['grid']
tattr = rec['terrain_attr']      # 108 codes x 4 quadrants [TL,TR,BL,BR]
px0, py0 = rec['start_x'], rec['start_y']   # player half-cells

dangrp = rd('DANGRP.DAT')
bank = 0                          # EXE table 0x81D8[record 0] = 0
BLANK = bytes(TILE_BYTES)         # zeroed tile = blank (FUN_48c9_0b0a)


def tile_pixels(tid):
    """DANGRP tile -> 24x12 px list (palette index 0..7)."""
    if tid is None:
        return [0] * (TILE_W * TILE_H)
    off = bank * BANK_SIZE + tid * TILE_BYTES
    if off < 0 or off + TILE_BYTES > len(dangrp):
        return [0] * (TILE_W * TILE_H)     # outside the 41-tile bank -> blank
    return decode_planar_seq(dangrp[off:off + TILE_BYTES], TILE_W, TILE_H)


# ---- optional e3 overlay sprites (CHARAGRP entries type-41) ------------
charagrp = rd('CHARAGRP.DAT') if SHOW_OVERLAY else b''
CH_ENTRY = 0x90                    # 108B sprite + 36B mask, FUN_48c9_0b34


def overlay_pixels(otype):
    """obj display code -> (sprite px, mask bits) or (None, None).
    slot = otype+1 in scratch segment -> CHARAGRP entry (otype-41)."""
    ent = otype - 41
    off = ent * CH_ENTRY
    if off < 0 or off + CH_ENTRY > len(charagrp):
        return None, None
    spr = decode_planar_seq(charagrp[off:off + TILE_BYTES], TILE_W, TILE_H)
    mask = charagrp[off + TILE_BYTES:off + CH_ENTRY]   # 36B = 12 rows x 3B
    bits = []
    for row in range(TILE_H):
        for bi in range(3):
            b = mask[row * 3 + bi]
            for k in range(8):
                bits.append((b >> (7 - k)) & 1)
    return spr, bits


# ---- compose the window ----------------------------------------------
overlays = {}
if SHOW_OVERLAY:
    for o in flo.get('overlays3', []):
        overlays[(o['x'], o['y'])] = o['type']

win_px = [0] * (WIN_COLS * TILE_W * WIN_ROWS * TILE_H)
for row in range(WIN_ROWS):
    for col in range(WIN_COLS):
        hx = px0 - 7 + col          # half-cell x, window origin (x-7, y-6)
        hy = py0 - 6 + row
        q = (hy & 1) * 2 + (hx & 1)  # quadrant TL,TR,BL,BR
        if GRID_MODE == 'yx':
            cx, cy = hx >> 1, hy >> 1
        else:
            cx, cy = hy >> 1, hx >> 1
        tid = None
        if 0 <= cx < W and 0 <= cy < H:
            code = grid[cy * W + cx] if GRID_MODE == 'yx' else grid[cx * H + cy]
            tid = tattr[code][q]
            if BASE_PLUS_ONE:
                tid += 1
        px = tile_pixels(tid)
        otype = overlays.get((hx, hy))
        if otype is not None:
            spr, bits = overlay_pixels(otype)
            if spr is not None:
                px = [s if m else p for p, s, m in zip(px, spr, bits)]
        # blit 24x12 tile at (col*24, row*12) in the window
        for y in range(TILE_H):
            dst = (row * TILE_H + y) * (WIN_COLS * TILE_W) + col * TILE_W
            win_px[dst:dst + TILE_W] = px[y * TILE_W:(y + 1) * TILE_W]

W_PX = WIN_COLS * TILE_W           # 360
H_PX = WIN_ROWS * TILE_H           # 156

out = '/tmp/eydrun'
save_png(win_px, W_PX, H_PX, f'{out}/render_check_rec0_f0_3x.png', scale=3)
save_png(win_px, W_PX, H_PX, f'{out}/render_check_rec0_f0_1x.png', scale=1)

# ---- full-floor render (same composition rule) for maze coherence check
MH, MW = H * 2, W * 2                       # half-cell dims 100 x 42
map_px = [0] * (MW * TILE_W * MH * TILE_H)
for hy in range(MH):
    for hx in range(MW):
        q = (hy & 1) * 2 + (hx & 1)
        code = grid[(hy >> 1) * W + (hx >> 1)]
        tid = tattr[code][q]
        if BASE_PLUS_ONE:
            tid += 1
        px = tile_pixels(tid)
        otype = overlays.get((hx, hy))
        if otype is not None:
            spr, bits = overlay_pixels(otype)
            if spr is not None:
                px = [s if m else p for p, s, m in zip(px, spr, bits)]
        for y in range(TILE_H):
            dst = (hy * TILE_H + y) * (MW * TILE_W) + hx * TILE_W
            map_px[dst:dst + TILE_W] = px[y * TILE_W:(y + 1) * TILE_W]
save_png(map_px, MW * TILE_W, MH * TILE_H, f'{out}/render_check_fullmap_f0_1x.png', scale=1)
print('full map %dx%d half-cells -> %dx%d px' % (MW, MH, MW * TILE_W, MH * TILE_H))

# 640x200 screen mock: view window at (SCREEN_X0, SCREEN_Y0)
scr = [0] * (640 * 200)
for y in range(H_PX):
    for x in range(W_PX):
        scr[(SCREEN_Y0 + y) * 640 + SCREEN_X0 + x] = win_px[y * W_PX + x]
save_png(scr, 640, 200, f'{out}/render_check_screen_3x.png', scale=3)

# console summary for the report
print(f'record {REC} floor {FLOOR}: W={W} H={H} cells, player half-cell ({px0},{py0})')
print(f'window half-cells x {px0-7}..{px0-7+WIN_COLS-1}  y {py0-6}..{py0-6+WIN_ROWS-1}')
cells = {}
for row in range(WIN_ROWS):
    for col in range(WIN_COLS):
        hx, hy = px0 - 7 + col, py0 - 6 + row
        cx, cy = hx >> 1, hy >> 1
        if 0 <= cx < W and 0 <= cy < H:
            cells[(cx, cy)] = grid[cy * W + cx]
print('distinct grid codes in view:', sorted(set(cells.values())))
print('wrote render_check_rec0_f0_3x.png / _1x.png / render_check_screen_3x.png')
