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
  tileW: 24, tileH: 12, cols: 15, rows: 10, count: 150,
  viewX: 32, viewY: 16, viewW: 360, viewH: 156,
};

export class MapScreen {
  constructor() {
    this.atlas = null;
    this.data = {};
    this.tileData = new Array(MAP.count).fill(null);
    this.chrome = null;
    this.panelGeo = null;
  }

  async load(base) {
    const loadJSON = async (p) => {
      const r = await fetch(base + '/' + p);
      if (!r.ok) throw new Error(p + ' ' + r.status);
      return r.json();
    };
    const loadImg = async (p) => {
      const img = new Image();
      img.src = base + '/' + p;
      await img.decode();
      return img;
    };
    this.data = await loadJSON('data/map_layout.json');
    const meta = await loadJSON('data/map_tiles.json');
    Object.assign(MAP, { tileW: meta.tile_w, tileH: meta.tile_h,
                         cols: meta.cols, rows: meta.rows, count: meta.count });
    this.atlas = await loadImg('gfx/map_tiles.png');
    this.chrome = await loadImg('gfx/chrome_map.png');
    this.panelGeo = await loadJSON('data/map_panel.json');

    // 拆出每块图元的像素(整数调色板索引),供逐像素比对/测试用
    const cv = document.createElement('canvas');
    cv.width = this.atlas.width; cv.height = this.atlas.height;
    const c = cv.getContext('2d', { willReadFrequently: true });
    c.drawImage(this.atlas, 0, 0);
    const px = c.getImageData(0, 0, this.atlas.width, this.atlas.height);
    for (let i = 0; i < MAP.count; i++) {
      const tx = (i % MAP.cols) * MAP.tileW, ty = Math.floor(i / MAP.cols) * MAP.tileH;
      const arr = [];
      for (let y = 0; y < MAP.tileH; y++) {
        for (let x = 0; x < MAP.tileW; x++) {
          const o = ((ty + y) * this.atlas.width + (tx + x)) * 4;
          arr.push([px.data[o], px.data[o + 1], px.data[o + 2]]);
        }
      }
      this.tileData[i] = arr;
    }
    return this;
  }

  drawTile(ctx, id, dx, dy) {
    const tx = (id % MAP.cols) * MAP.tileW, ty = Math.floor(id / MAP.cols) * MAP.tileH;
    ctx.drawImage(this.atlas, tx, ty, MAP.tileW, MAP.tileH, dx, dy, MAP.tileW, MAP.tileH);
  }

  drawView(ctx) {
    const m = this.data.tiles || [];
    for (let r = 0; r < m.length; r++) {
      const row = m[r];
      if (!row) continue;
      for (let c = 0; c < row.length; c++) {
        const id = row[c];
        if (id >= 0 && id < MAP.count) {
          this.drawTile(ctx, id, MAP.viewX + c * MAP.tileW, MAP.viewY + r * MAP.tileH);
        }
      }
    }
  }

  // 地图全屏:chrome(左水边 + 上下装饰带 + 右面板镶边)→ 图块视口 → 面板文字
  draw(ctx, font) {
    ctx.fillStyle = '#000';
    ctx.fillRect(0, 0, 640, 200);
    if (this.chrome) ctx.drawImage(this.chrome, 0, 0);
    this.drawView(ctx);
    if (font && this.panelGeo) {
      for (const row of this.panelGeo.text_rows) {
        font.draw(ctx, row.text, row.x, row.y, '#fff');
      }
    }
  }
}

if (typeof window !== 'undefined') {
  window.MAP = MAP;
  window.MapScreen = MapScreen;
}
