// map.js — 伊忍道 JS 重制:世界地图屏(第 7 步,静态地图视口)
//
// 数据来源(docs/map-screen-notes.md §8):
//   * 图块  = MAPGRP.DAT 150 × 108B 三平面 [P0][P2][P1] 24×12 → assets/gfx/map_tiles.png
//   * 布局  = 从 DOSBox-X 实机帧逐格反查得到(布局表在 MAIN.EXE 内,尚未定位)
//
// 坐标系(640×200 逻辑分辨率):
//   地图视口  x 32..379, y 16..171  → 15 × 13 个 24×12 图块(末列被面板裁掉 12px)
//   左水边    x 0..31              (待逆向)
//   右面板    x 380..639           (待逆向)

export const MAP = {
  tileW: 24,
  tileH: 12,
  cols: 15,
  rows: 13,
  x: 32,          // 第 0 列左缘
  y: 16,          // 第 0 行上缘
  viewW: 348,     // x 32..379
  viewH: 156,     // y 16..171
};

export class MapScreen {
  constructor() {
    this.sheet = null;      // ImageBitmap/HTMLImageElement
    this.layout = null;     // { tiles: number[][] }
    this.ready = false;
  }

  async load(base = '../assets') {
    const [sheet, layout] = await Promise.all([
      new Promise((res, rej) => {
        const im = new Image();
        im.onload = () => res(im);
        im.onerror = () => rej(new Error('map_tiles.png'));
        im.src = `${base}/gfx/map_tiles.png`;
      }),
      fetch(`${base}/data/map_layout.json`).then(r => r.json()),
    ]);
    this.sheet = sheet;
    this.layout = layout;
    this.ready = true;
    return this;
  }

  /** 把一个 24×12 图块画到 (dx,dy)。图块排布:15 列 × 10 行。 */
  drawTile(ctx, id, dx, dy) {
    const sx = (id % 15) * MAP.tileW;
    const sy = ((id / 15) | 0) * MAP.tileH;
    ctx.drawImage(this.sheet, sx, sy, MAP.tileW, MAP.tileH, dx, dy, MAP.tileW, MAP.tileH);
  }

  /** 只画地图视口(不含左水边 / 右面板)。 */
  drawView(ctx) {
    if (!this.ready) return;
    const { tiles } = this.layout;
    for (let r = 0; r < MAP.rows; r++) {
      for (let c = 0; c < MAP.cols; c++) {
        const id = tiles[r][c];
        if (id === undefined || id < 0) continue;
        this.drawTile(ctx, id, MAP.x + c * MAP.tileW, MAP.y + r * MAP.tileH);
      }
    }
  }
}
