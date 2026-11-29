// font.js — 伊忍道字模渲染
//  - 11px 常规字体:STDCP12.PAT(16×11 单元格,atlas.png + index.json)→ CJK 全宽 16px
//  - 8×11 ASCII 位图:MAIN.EXE fo 0x4FBB0,步长 12B,0x20..0x7F(ascii11.json)
//  - 14px 密码字体:MAIN.EXE 0xA115 表(16×14)+ 半角标点(password14.json)
export class GameFont {
  constructor() {
    this.map = null;
    this.atlas = null;
    this.tinted = new Map(); // color → canvas
    this.pwd = null;
  }

  async load(atlasUrl, indexUrl) {
    const [img, idx, ascii] = await Promise.all([
      new Promise((res, rej) => {
        const im = new Image();
        im.onload = () => res(im);
        im.onerror = () => rej(new Error('atlas load fail: ' + atlasUrl));
        im.src = atlasUrl;
      }),
      fetch(indexUrl).then((r) => r.json()),
      fetch('../assets/gfx/font/ascii11.json').then((r) => r.json()),
    ]);
    this.atlas = img;
    this.map = idx.map;
    this.ascii = ascii.glyphs;
    this.cellW = idx.cell_w;
    this.cellH = idx.cell_h;
    this.cols = idx.cols;
    this.count = idx.glyph_count;
  }

  async loadPassword(url) {
    this.pwd = await fetch(url).then((r) => r.json());
  }

  _tinted(color) {
    let c = this.tinted.get(color);
    if (!c) {
      c = document.createElement('canvas');
      c.width = this.atlas.width;
      c.height = this.atlas.height;
      const g = c.getContext('2d');
      g.drawImage(this.atlas, 0, 0);
      g.globalCompositeOperation = 'source-in';
      g.fillStyle = color;
      g.fillRect(0, 0, c.width, c.height);
      g.globalCompositeOperation = 'source-over';  // 之后 fillRect 才能画 ASCII 位图
      this.tinted.set(color, c);
    }
    return c;
  }

  // 两字节码 → STDCP12.PAT 字模槽位(仅 CJK);ASCII 走 drawAscii
  cell(ch) {
    return this.map[ch] === undefined ? -1 : this.map[ch];
  }

  // 8×11 ASCII 位图(高位在左),逐像素画在 per-color 缓存上
  drawAscii(ctx, ch, x, y) {
    const g = this.ascii[ch.codePointAt(0)];
    if (!g) return;
    for (let r = 0; r < 11; r++) {
      const bits = g[r] || 0;
      for (let b = 0; b < 8; b++) {
        if (bits & (0x80 >> b)) ctx.fillRect(x + b, y + r, 1, 1);
      }
    }
  }

  charW(ch) { return ch.codePointAt(0) < 0x80 ? 8 : 16; }

  measure(str) {
    let w = 0;
    for (const ch of str) w += this.charW(ch);
    return w;
  }

  // 11px 常规字体:y = 字模单元顶(实测字形 ink 即行 0..10)
  draw(ctx, str, x, y, color = '#fff', form = null) {
    const atlas = this._tinted(color);
    let cx = x;
    ctx.fillStyle = color;          // drawAscii 用 fillRect,需自带颜色
    for (const ch of str) {
      if (ch === '\uFF1A' && form !== 'atlas') {   // 全角「:」= 16px 格右对齐 ASCII ':'(map 面板);
        this.drawAscii(ctx, ':', cx + 8, y);      // namegrid 屏为 atlas 字形(form:'atlas',冒点 +7)
        cx += 16;
        continue;
      }
      const w = this.charW(ch);
      if (ch.codePointAt(0) < 0x80) {
        this.drawAscii(ctx, ch, cx, y);     // 8×11 ASCII 位图
      } else {
        const i = this.cell(ch);
        if (i >= 0) {
          const sx = (i % this.cols) * this.cellW;
          const sy = ((i / this.cols) | 0) * this.cellH;
          ctx.drawImage(atlas, sx, sy, this.cellW, this.cellH, cx, y, this.cellW, this.cellH);
        }
      }
      cx += w;
    }
  }

  // 14px 密码字体(逐像素,字集极小):全宽 16px / 半角标点 8px
  measurePwd(str) {
    let w = 0;
    for (const ch of str) w += this.pwd.glyphs[ch] ? 16 : 8;
    return w;
  }

  drawPwd(ctx, str, x, y, color = '#fff') {
    let cx = x;
    for (const ch of str) {
      const rows = this.pwd.glyphs[ch];
      const hw = this.pwd.halfwidth[ch];
      const src = rows || hw;
      if (src) {
        const bits = rows ? 16 : 8;
        ctx.fillStyle = color;
        for (let r = 0; r < 14; r++) {
          const v = parseInt(src[r], 16);
          const mask = (b) => (rows ? (0x8000 >> b) : (0x80 >> b));
          for (let b = 0; b < bits; b++)
            if (v & mask(b)) ctx.fillRect(cx + b, y + r, 1, 1);
        }
      }
      cx += rows ? 16 : 8;
    }
  }
}
