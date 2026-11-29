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

  draw(ctx, font, cur = null) {
    if (!this.ready) return;
    const c = cur || this.cursorCell();
    const { ops, cursor } = this.json;
    ctx.fillStyle = '#000';
    ctx.fillRect(0, 0, 640, 200);
    ctx.drawImage(this.chrome, 0, 0);
    for (const o of ops) {
      if (o.sel) continue; // 光标格字形最后画
      font.draw(ctx, o.ch, o.x, o.y, 'white', o.form);
    }
    // 光标 = 黄块 16×12 + 黑字形
    ctx.fillStyle = 'rgb(255,255,85)';
    ctx.fillRect(c.x, c.y, cursor.w, cursor.h);
    const sel = ops.find((o) => o.sel && o.x === c.x && o.y === c.y) ||
      ops.find((o) => o.x === c.x && o.y === c.y);
    if (sel) font.draw(ctx, sel.ch, c.x, c.y, 'black');
  }
}
