// save.js — 存档屏回放(assets/data/save_screen.json + save_chrome.png + gfx/save/*)
// 产物来自 tools/extract_save.py(自证 chrome+回放 == 实机参考帧 0 px)。
// 动态元素:高亮黄条(选中槽)+ 槽文字色(选中黑/未选中白)+ 白箭头光标。

export class SaveScreen {
  constructor() {
    this.json = null;
    this.chrome = null;
    this.sprites = {};
    this.imgs = {};
    this.ready = false;
  }

  async load(base = '../assets') {
    this.json = await (await fetch(`${base}/data/save_screen.json`)).json();
    const [chrome, portrait, item, cursor] = await Promise.all([
      this._img(`${base}/gfx/save_chrome.png`),
      this._img(`${base}/gfx/save/portrait.png`),
      this._img(`${base}/gfx/save/item_icon.png`),
      this._img(`${base}/gfx/save/cursor.png`),
    ]);
    this.chrome = chrome;
    this.sprites = { portrait, item_icon: item, cursor };
    for (const s of this.json.sprites) this.imgs[s.name] = this.sprites[s.name];
    this.ready = true;
    return this;
  }

  async _img(src) {
    const i = new Image();
    i.src = src;
    await i.decode();
    return i;
  }


  // sel: 0..3(0..2=槽,3=中斷)。条 168×12@(216, 96),行距 12;光标随行移动
  draw(ctx, font, sel = 0) {
    if (!this.ready) return;
    const { selbar: bar, ops, sprites } = this.json;
    ctx.fillStyle = '#000';
    ctx.fillRect(0, 0, 640, 200);
    ctx.drawImage(this.chrome, 0, 0);

    // ① 高亮黄条
    ctx.fillStyle = 'rgb(255,255,85)';
    ctx.fillRect(bar.x, bar.y + sel * bar.pitch, bar.w, bar.h);

    // ② 文字(槽行按 sel 切换 黑/白,其余按抄录色)
    for (const o of ops) {
      let color = o.color;
      if ('row' in o) color = (o.row === sel) ? 'black' : 'white';
      font.draw(ctx, o.ch, o.x, o.y, color);
    }

    // ③ 精灵(立绘/道具整矩形;光标 RGBA 透明)
    for (const s of sprites) {
      const im = this.imgs[s.name];
      if (s.name === 'cursor') {
        ctx.drawImage(im, s.x, s.y + sel * bar.pitch);
      } else {
        ctx.drawImage(im, s.x, s.y);
      }
    }
  }
}
