#!/usr/bin/env bash
# verify_screens.sh — JS 重制各屏 vs 实机参考帧 逐像素回归
#
# 用法: bash tools/verify_screens.sh
# 需要: chromium, magick(IM), python3-PIL;无需 DOSBox。
#
# 管线(经实验钉死,docs/step8-exploration.md 附录):
#   chromium --headless=new --virtual-time-budget=8000   ← 必须!不加会因
#     模块 async 加载竞态拍到全黑帧(误报 41.6% 差异)
#   截图裁 1920x600+16+16(3× DPR)→ -filter point -resize 640x200!
#   差异 = PIL ImageChops.difference + 阈值 max>30
# 参考帧一律 assets/refs/(640×200);map 屏含角色精灵属动态区,0.3% 以内属正常。
set -u
cd "$(dirname "$0")/.."
PORT=8612
OUT=.work/verify
mkdir -p "$OUT"

python3 -m http.server $PORT >/dev/null 2>&1 &
SRV=$!
trap 'kill $SRV 2>/dev/null' EXIT
sleep 0.5

declare -A REF=(
  [title]=assets/refs/title.png
  [password]=assets/refs/password.png
  [menu]=assets/refs/menu.png
  [map]=assets/refs/map.png
  [town]=assets/refs/town_menu.png
  [save]=assets/refs/save_dialog.png
  [namegrid]=assets/refs/namegrid.png
  [namegrid_named]=assets/refs/namegrid_named.png
)

for s in title password menu map town save namegrid namegrid_named; do
  # 屏幕参数:namegrid_named = 名格 + 名字「入久」+ 光标 [3,3](对实机帧 name2)
  case "$s" in
    namegrid_named) U="screen=namegrid&name=%E5%85%A5%E4%B9%85&ngcell=3,3" ;;
    *) U="screen=$s&blink=0" ;;
  esac
  rm -f "$OUT/${s}.wf."*
  for try in 1 2 3; do
    D=$(mktemp -d /tmp/eydverify.XXXX)
    chromium --headless=new --disable-gpu --no-sandbox \
      --virtual-time-budget=8000 --user-data-dir="$D" \
      --screenshot="$OUT/$s.png" --window-size=1960,660 \
      "http://localhost:$PORT/js/index.html?$U&v=$(date +%s%N)" >/dev/null 2>&1
    rm -rf "$D"
    magick "$OUT/$s.png" -crop 1920x600+16+16 +repage -filter point -resize 640x200\! "$OUT/${s}_640.png"
    # 每屏 3 拍取白色最多帧:async 加载竞态会拍到全黑/半帧(白字缺失),
    # 完整帧白色最多;离屏单 blit 后半帧已不可能,全黑竞态仍在 → 取 max 兑底
    WF=$(magick "$OUT/${s}_640.png" -colorspace gray -threshold 95% -format "%[fx:mean]" info:)
    echo "$WF" > "$OUT/${s}.wf.$try"
    cp "$OUT/${s}_640.png" "$OUT/${s}_try$try.png"
  done
  BT=$(python3 -c "import glob; fs=sorted(glob.glob('$OUT/${s}.wf.*'), key=lambda f: -float(open(f).read())); print(fs[0].rsplit('.',1)[1])")
  cp "$OUT/${s}_try$BT.png" "$OUT/${s}_640.png"
done

python3 - "$OUT" << 'EOF'
import sys
from PIL import Image, ImageChops
import numpy as np
out = sys.argv[1]
refs = {'title': 'assets/refs/title.png', 'password': 'assets/refs/password.png',
        'menu': 'assets/refs/menu.png', 'map': 'assets/refs/map.png',
        'town': 'assets/refs/town_menu.png', 'save': 'assets/refs/save_dialog.png',
        'namegrid': 'assets/refs/namegrid.png',
        'namegrid_named': 'assets/refs/namegrid_named.png'}
print('%-9s %8s  %s' % ('screen', 'diff', 'note'))
for s, r in refs.items():
    a = Image.open(r).convert('RGB')
    b = Image.open(f'{out}/{s}_640.png').convert('RGB')
    m = np.array(ImageChops.difference(a, b)).max(2) > 30
    pct = 100 * m.sum() / 128000
    note = 'OK' if pct == 0 else ('sprite only?' if pct < 0.5 else 'CHECK')
    print('%-9s %6d %.2f%%  %s' % (s, m.sum(), pct, note))
EOF
