// town.js — 伊忍道 JS 重制:城镇屏(第 8 步,实机帧逐像素抄录)
//
// 数据来源(docs/step8-exploration.md):
//   * chrome = assets/gfx/town_chrome.png   静态底图(边框/框体/面板;文字与精灵区已抹)
//   * ops    = assets/data/town_screen.json 逐字绘制坐标(tools/extract_town.py 反查字模掩码得到)
//   * 精灵   = assets/gfx/town/*.png        NPC 立绘/道具图标/光标(动态,暂自参考帧裁出)
//
// 验证:tools/extract_town.py 断言 chrome + 回放 == 参考帧(0 px),浏览器渲染同样逐像素比对。
//
// 屏幕布局(640×200):
//   客棧框(标签+道具内窗) | 对话框(立绘+台词+友好:0) | 右面板(同地图)
//   命令框1 住宿/會面/存檔/分別/離開 | 框2 查看/結盟/交談/攻擊/告辭 | 框3 姓名表头+目的/情報/工作/信長

export class TownScreen {
  constructor() {
    this.doc = null;
    this.chrome = null;
    this.sprites = new Map();
  }

  async load(base) {
    const r = await fetch(base + '/data/town_screen.json');
    if (!r.ok) throw new Error('town_screen.json ' + r.status);
    this.doc = await r.json();
    const loadImg = async (p) => {
      const img = new Image();
      img.src = base + '/' + p;
      await img.decode();
      return img;
    };
    this.chrome = await loadImg('gfx/town_chrome.png');
    for (const s of this.doc.sprites) {
      this.sprites.set(s.src, await loadImg(s.src));
    }
    return this;
  }

  draw(ctx, font) {
    const COLORS = {
      black: '#000', white: '#fff', blue: '#5555ff', red: '#ff5555',
      yellow: '#ffff55', green: '#55ff55', magenta: '#ff55ff', cyan: '#55ffff',
    };
    ctx.fillStyle = '#000';
    ctx.fillRect(0, 0, 640, 200);
    if (this.chrome) ctx.drawImage(this.chrome, 0, 0);
    for (const s of (this.doc ? this.doc.sprites : [])) {
      const img = this.sprites.get(s.src);
      if (img) ctx.drawImage(img, s.x, s.y);
    }
    if (font && this.doc) {
      for (const op of this.doc.ops) {
        font.draw(ctx, op.ch, op.x, op.y, COLORS[op.color] || '#fff');
      }
    }
  }
}
