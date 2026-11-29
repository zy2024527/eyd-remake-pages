// 选字格(請輸入姓名/請選擇國字)—— assets/refs/namegrid.png 逐像素重制
// 数据:assets/data/namegrid.json(77 op,全白字)+ 光标 = 16×12 黄块 + 黑字形(同 save 行模型)
// draw(ctx, font, cur):cur = {x, y} 光标格;默认 json.cursor
export class NameGridScreen {
  constructor() {
    this.json = null;
    this.chrome = null;
    this.ready = false;
  }

  async load(base = '../assets') {
    this.json = await (await fetch(`${base}/data/namegrid.json`)).json();
    const i = new Image();
    i.src = `${base}/gfx/namegrid_chrome.png`;
    await i.decode();
    this.chrome = i;
    this.ready = true;
    return this;
  }

  cursorCell() {
    return { x: this.json.cursor.x, y: this.json.cursor.y };
  }

  draw(ctx, font, cur = null, name = '') {
    if (!this.ready) return;
    const c = cur || this.cursorCell();
    const { ops, cursor } = this.json;
    ctx.fillStyle = '#000';
    ctx.fillRect(0, 0, 640, 200);
    ctx.drawImage(this.chrome, 0, 0);
    for (const o of ops) {
      this._glyph(ctx, font, o, o.x, o.y, 'white');   // 全部白字(含 f0008 光标格底字)
    }
    // 名字行:3 条固定白虚线(槽 0..2,x+1..x+15 @y45)+ 名字(≤2 字,x=288+16k,y40)
    ctx.fillStyle = '#fff';
    for (let k = 0; k < 3; k++) ctx.fillRect(241 + 16 * k, 45, 15, 1);
    for (let k = 0; k < (name || '').length && k < 2; k++) {
      font.draw(ctx, name[k], 288 + 16 * k, 40, 'white');
    }
    // 光标 = 黄块 16×12 + 黑字形
    ctx.fillStyle = 'rgb(255,255,85)';
    ctx.fillRect(c.x, c.y, cursor.w, cursor.h);
    const sel = ops.find((o) => o.sel && o.x === c.x && o.y === c.y) ||
      ops.find((o) => o.x === c.x && o.y === c.y);
    if (sel) this._glyph(ctx, font, sel, c.x, c.y, 'black');
  }

  // 字形绘制:op.ch 为字模字符(font.draw)或 'bmp:xxxx,...' 位图(逐像素)
  _glyph(ctx, font, o, x, y, color) {
    if (o.ch.startsWith('bmp:')) {
      ctx.fillStyle = color;
      const rows = o.ch.slice(4).split(',');
      for (let dy = 0; dy < rows.length; dy++) {
        const v = parseInt(rows[dy], 16);
        for (let dx = 0; dx < 16; dx++) {
          if (v & (0x8000 >> dx)) ctx.fillRect(x + dx, y + dy, 1, 1);
        }
      }
    } else {
      font.draw(ctx, o.ch, x, y, color, o.form);
    }
  }
}
