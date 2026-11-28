#!/bin/bash
# 一键提取全部资源 → assets/{gfx,text,data,audio}/
# 用法: ./extract_all.sh [游戏目录]
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
GAME=${1:-/home/zy/game/eyd}
ASSETS=$(dirname "$HERE")/assets
echo "== 图形 (NPK + 图形 DAT) =="
python3 "$HERE/extract_gfx.py" "$GAME" "$ASSETS"
echo "== 文本 (MSG/DMSG/SERIFU/YOUJUTU) =="
python3 "$HERE/extract_text.py" "$GAME" "$ASSETS"
echo "== 数据 (NIHONMAP/DANJON/CIM/存档) =="
python3 "$HERE/extract_data.py" "$GAME" "$ASSETS"
echo "== 清单 =="
"$HERE/manifest.sh" "$GAME" "$ASSETS/MANIFEST.md"
echo "完成 → $ASSETS"
