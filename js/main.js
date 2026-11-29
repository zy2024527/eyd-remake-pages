// main.js — 伊忍道 JS 重制:标题→密码→菜单 最小闭环
// 画布 640×200(EGA mode 0x0E 逻辑分辨率;实机行倍增显示,重制版直接 640×200 后整数放大)
// 布局/配色全部取自 DOSBox-X 实机截图度量(docs/runtime-notes.md)
import { GameFont } from './font.js';
import { MapScreen } from './map.js';
import { TownScreen } from './town.js';
import { SaveScreen } from './save.js';
import { NameGridScreen } from './namegrid.js';

const W = 640, H = 200;
const canvas = document.getElementById('screen');
// 全部绘制走离屏 back,每帧末尾一次 blit 到可见画布——
// headless 截图偶发抓到半帧(文字未上色),单次 blit 使其结构上不可能
const back = document.createElement('canvas');
back.width = W; back.height = H;
const ctx = back.getContext('2d');
ctx.imageSmoothingEnabled = false;
const front = canvas.getContext('2d');
front.imageSmoothingEnabled = false;

// ---- EGA 标准色(DOSBox 调色板 85/255) ----
const C = {
  black: '#000000', white: '#ffffff',
  blue: '#5555ff', red: '#ff5555', yellow: '#ffff55',
  green: '#55ff55', cyan: '#55ffff',
};

// ---- 布局常量(逻辑坐标,来自实机逐像素度量) ----
const L = {
  logo: { x: 72, y: 37 },                    // LOGO.png 512×84,1:1 绘制
  titlePrompt: { x: 280, y: 152 },           // 「請按任意鍵」白色 11px(实测 x=281)
  pwdBox: { x: 0, y: 0, w: 208, h: 46 },
  pwdRow1: { x: 0, y: 0 },                   // 「密碼:」14px 表字 蓝 + 半角冒号 黑 + 下划线
  pwdUnderline: { x: 40, y: 14, w: 8, h: 2 },
  pwdRow2: { x: 8, y: 22 },                  // 「請輸入正確密碼 「地月火」」 14px(青/黑/红)
  menuBox: { x: 217, y: 36, w: 206, h: 72 },
  menuRows: [
    { x: 224, y: 40, text: '１．開始新遊戲' },
    { x: 224, y: 52, text: '２．繼續進度檔案' },
    { x: 224, y: 64, text: '３．製作進度檔案' },
    { x: 264, y: 88, text: '執行甚麼？' },   // 提示行(全角？)
  ],
  selBar: { x: 224, y: 40, w: 192, h: 12 },  // 选中行黄条(蓝内区行槽)
};

const font = new GameFont();
const mapScreen = new MapScreen();
const townScreen = new TownScreen();
const saveScreen = new SaveScreen();
const namegridScreen = new NameGridScreen();
let logoImg = null;
const state = { screen: 'title', sel: 0, blink: 0, flash: null, saveSel: 0, ng: null, ngName: '' };
// 测试钩子:?screen=title|password|menu|flash&sel=0..2 便于无头截图验证
{
  const q = new URLSearchParams(location.search);
  if (q.get('screen')) state.screen = q.get('screen');
  if (q.get('sel') !== null) { state.sel = +q.get('sel') | 0; state.saveSel = state.sel; }
  if (q.get('flash')) state.flash = q.get('flash');
  if (q.get('blink') !== null) state.blink = +q.get('blink') | 0;
  if (q.get('name')) state.ngName = q.get('name');
  if (q.get('ngcell')) {            // col,row → 光标格(验证钩子)
    const [cc, rr] = q.get('ngcell').split(',').map(Number);
    state.ng = { x: 168 + 40 * cc, y: 88 + 12 * rr };
  }
}

// ---- 绘制原语 ----
function checker(x, y, w, h, a, b) {
  for (let j = y; j < y + h; j++)
    for (let i = x; i < x + w; i++) {
      ctx.fillStyle = ((i + j) & 1) ? b : a;
      ctx.fillRect(i, j, 1, 1);
    }
}

// 菜单框:金色抖动渐变边框(黑/YW/GR/RK 四带 + 侧边 RK/RY),蓝底
function drawMenuBox() {
  // 实机逐像素反推:黑外缘 + 红实线 + R/K 棋盘(2px) + R/Y 棋盘(3px) + 蓝内区;四角 4×4 角饰
  const { x, y, w, h } = L.menuBox;
  const px = (dx, dy, c) => { ctx.fillStyle = c; ctx.fillRect(x + dx, y + dy, 1, 1); };
  const K = C.black, R = C.red, Y = C.yellow, W = C.white, G = C.green;
  ctx.fillStyle = C.blue;                        // 内区 x+7..x+w-8, y+4..y+h-5
  ctx.fillRect(x + 7, y + 4, w - 14, h - 8);
  for (let dy = 4; dy < h - 4; dy++) {            // 左右侧边
    const e = (dy % 2) === 0;
    px(0, dy, K); px(1, dy, R); px(2, dy, e ? R : K); px(3, dy, e ? K : R);
    px(4, dy, e ? R : Y); px(5, dy, e ? Y : R); px(6, dy, e ? R : Y);
    px(w - 7, dy, e ? Y : R); px(w - 6, dy, e ? R : Y); px(w - 5, dy, e ? Y : R);
    px(w - 4, dy, e ? R : K); px(w - 3, dy, e ? K : R); px(w - 2, dy, R); px(w - 1, dy, K);
  }
  for (const dy of [0, h - 4]) {                 // 上下外缘横条
    for (let dx = 0; dx < w; dx++) px(dx, dy, K);
    px(1, dy, R); px(2, dy, R); px(w - 3, dy, R); px(w - 2, dy, R);
  }
  for (const base of [1, h - 3]) {               // 三条内带:YW / GR / KR
    for (let dx = 4; dx < w - 4; dx++) {
      const p = dx % 2;
      px(dx, base, p ? W : Y); px(dx, base + 1, p ? R : G); px(dx, base + 2, p ? R : K);
    }
  }
  const LC = ['KRRK', 'YYRK', 'YRRK', 'KRRK'];   // 四角 4×4 角饰(实测)
  const RC = ['KRRK', 'KRYY', 'KRRY', 'KRRK'];
  for (const cy of [0, h - 4]) {
    for (let r = 0; r < 4; r++) for (let c = 0; c < 4; c++) {
      const pick = (s) => (s === 'K' ? K : s === 'R' ? R : Y);
      px(c, cy + r, pick(LC[r][c]));
      px(w - 4 + c, cy + r, pick(RC[r][c]));
    }
  }
}

function drawPwdBox() {
  // 实机:纯白矩形 208×46@(0,0),无边框
  const b = L.pwdBox;
  ctx.fillStyle = C.white;
  ctx.fillRect(b.x, b.y, b.w, b.h);
}

// ---- 画面 ----
function drawTitle() {
  ctx.fillStyle = C.black; ctx.fillRect(0, 0, W, H);
  ctx.drawImage(logoImg, L.logo.x, L.logo.y);
  const t = '請按任意鍵';
  font.draw(ctx, t, L.titlePrompt.x, L.titlePrompt.y, C.white);
}

function drawPassword() {
  ctx.fillStyle = C.black; ctx.fillRect(0, 0, W, H);
  drawPwdBox();
  // 行1:密碼: (14px 表字 蓝 + 半角冒号 黑) + 输入位下划线
  font.drawPwd(ctx, '密碼', L.pwdRow1.x, L.pwdRow1.y, C.blue);
  font.drawPwd(ctx, ':', 32, L.pwdRow1.y, C.black);
  const u = L.pwdUnderline;
  ctx.fillStyle = C.black;
  ctx.fillRect(u.x, u.y, u.w, u.h);
  // 行2:請輸入正確密碼 「地月火」(原版即明示;校验已废)
  const p = L.pwdRow2;
  font.drawPwd(ctx, '請輸入正確密碼', p.x, p.y, C.cyan);
  let x = p.x + 7 * 16 + 16;                 // 7 全角 + 全角空格
  font.drawPwd(ctx, '「', x, p.y, C.black); x += 8;
  font.drawPwd(ctx, '地月火', x, p.y, C.red); x += 48;
  font.drawPwd(ctx, '」', x, p.y, C.black);
}

function drawMenu() {
  ctx.fillStyle = C.black; ctx.fillRect(0, 0, W, H);
  drawMenuBox();
  // 选中行黄条(蓝内区行槽)
  const sb = L.selBar;
  ctx.fillStyle = C.yellow;
  ctx.fillRect(sb.x, sb.y + state.sel * 12, sb.w, sb.h);
  L.menuRows.forEach((r, i) => {
    const isSel = i === state.sel && i < 3;
    font.draw(ctx, r.text, r.x, r.y, i < 3 ? (isSel ? C.black : C.white) : C.white);
  });
}

function drawFlash() {
  ctx.fillStyle = C.black; ctx.fillRect(0, 0, W, H);
  drawMenuBox();
  const msg = state.flash;
  font.draw(ctx, msg, (W - font.measure(msg)) / 2, 60, C.white);
  const sub = '按任意鍵返回';
  font.draw(ctx, sub, (W - font.measure(sub)) / 2, 90, C.yellow);
}

// 世界地图屏(第 7 步):左水边 + 地图视口 + 右面板 + 面板文字。
// chrome(左水边/面板镶边)由实机帧抄录(二进制源待逆向),文字用 STDCP12 字模重绘。
function drawMap() {
  mapScreen.draw(ctx, font);
}

// 城镇屏(第 8 步):实机帧逐像素抄录(tools/extract_town.py,chrome+回放断言 0 px)
function drawTown() {
  townScreen.draw(ctx, font);
}

function drawSave() {
  saveScreen.draw(ctx, font, state.saveSel | 0);
}

function drawNamegrid() {
  namegridScreen.draw(ctx, font, state.ng, state.ngName);
}

function render() {
  state.blink = (state.blink + 1) % 60;
  try {
    if (state.screen === 'title') drawTitle();
    else if (state.screen === 'password') drawPassword();
    else if (state.screen === 'menu') drawMenu();
    else if (state.screen === 'flash') drawFlash();
    else if (state.screen === 'map') drawMap();
    else if (state.screen === 'town') drawTown();
    else if (state.screen === 'save') drawSave();
    else if (state.screen === 'namegrid') drawNamegrid();
  } catch (err) {
    console.error('draw failed:', state.screen, err);   // 不再静默黑屏
    back.fillStyle = '#000'; back.fillRect(0, 0, 640, 200);
    font.draw(back, 'DRAW ERROR ' + state.screen, 8, 8, '#f55');
    font.draw(back, String(err).slice(0, 60), 8, 24, '#f55');
  }
  front.drawImage(back, 0, 0);   // 原子换帧
  requestAnimationFrame(render);
}

// ---- 输入 ----
window.addEventListener('keydown', (e) => {
  if (state.screen === 'title') { state.screen = 'password'; return; }
  if (state.screen === 'password') { state.screen = 'menu'; return; }
  if (state.screen === 'flash') { state.screen = 'menu'; return; }
  if (state.screen === 'map') { e.preventDefault(); return; }
  if (state.screen === 'town') { e.preventDefault(); return; }
  if (state.screen === 'save') {
    if (e.key === 'ArrowUp') { state.saveSel = ((state.saveSel | 0) + 3) % 4; }
    else if (e.key === 'ArrowDown') { state.saveSel = ((state.saveSel | 0) + 1) % 4; }
    else if (e.key === 'Enter') {
      // 第 4 行「中斷」→ 回選單;选槽(0..2)→ 进地图(读档/存档后续语义在第 11 步)
      state.screen = ((state.saveSel | 0) === 3) ? 'menu' : 'map';
    }
    else if (e.key === 'Escape') { state.screen = 'menu'; }
    e.preventDefault();
    return;
  }
  if (state.screen === 'namegrid') {
    // 光标在 8 列×8 行字格间移动(跳过空格,如 (208,112));Enter 选字待后续
    const COLS = [168, 208, 248, 288, 328, 368, 408, 448];
    const ROWS = [88, 100, 112, 124, 136, 148, 160, 172];
    const ops = namegridScreen.json.ops;
    const hasOp = (x, y) => ops.some((o) => o.x === x && o.y === y);
    let c = state.ng || namegridScreen.cursorCell();
    let ci = COLS.indexOf(c.x), ri = ROWS.indexOf(c.y);
    const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
    if (step) {
      for (let k = 1; k <= 8; k++) {
        const ni = ci + step[0] * k, nr = ri + step[1] * k;
        if (ni < 0 || ni > 7 || nr < 0 || nr > 7) break;
        if (hasOp(COLS[ni], ROWS[nr])) { ci = ni; ri = nr; break; }
      }
      state.ng = { x: COLS[ci], y: ROWS[ri] };
    } else if (e.key === 'Enter') {
      // 选字追加(实机:Enter 选中光标格字形,名字行即时显示,≤7 字)
      // 底行命令:前頁(x368)/後頁(x408)/結束(x448,y172)
      const op = ops.find((o) => o.x === c.x && o.y === c.y);
      if (c.y === 172 && c.x === 448) state.screen = 'map';       // 結束
      else if (c.y === 172) { /* 前頁/後頁:第二页字表未解(开放) */ }
      else if (op && op.ch && !op.ch.startsWith('bmp:') && state.ngName.length < 5) {
        state.ngName += op.ch;   // 名字 ≤5 字(实机 v3 钉死:名字行 5 槽 x=241+16k)
      }
    }
    e.preventDefault();
    return;
  }
  if (state.screen === 'menu') {
    if (e.key === 'ArrowUp') state.sel = (state.sel + 2) % 3;
    else if (e.key === 'ArrowDown') state.sel = (state.sel + 1) % 3;
    else if (e.key === 'Enter') {
      if (state.sel === 0) {                       // 開始新的遊戲 → 人物創建(選字格取名)
        state.ng = null; state.ngName = '';
        state.screen = 'namegrid';
      } else {                                     // 讀檔/製作 進度檔案 → 存檔屏(3 槽 + 中斷)
        state.saveSel = 0;
        state.screen = 'save';
      }
    }
    e.preventDefault();
  }
});

// ---- 启动 ----
await font.load('../assets/gfx/font/atlas.png', '../assets/gfx/font/index.json');
await font.loadPassword('../assets/gfx/font/password14.json');
logoImg = await new Promise((res, rej) => {
  const im = new Image();
  im.onload = () => res(im);
  im.onerror = () => rej(new Error('LOGO load fail'));
  im.src = '../assets/gfx/npk/LOGO.png';
});
await mapScreen.load('../assets');
await townScreen.load('../assets');
// 全部预载(勿按当前屏条件加载 —— 菜单运行时跳转过去会因未加载而绘制崩溃)
await saveScreen.load('../assets');
await namegridScreen.load('../assets');
render();
