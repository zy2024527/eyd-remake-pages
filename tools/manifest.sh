#!/bin/bash
# 生成 assets/MANIFEST.md:原作文件清单(文件/大小/md5/类别)
G=${1:-/home/zy/game/eyd}
OUT=${2:-/home/zy/game/eyd-remake/assets/MANIFEST.md}
{
  echo '# 原作文件清单'
  echo
  echo "生成脚本: tools/manifest.sh(源目录 \`$G\`)"
  echo
  echo '| 文件 | 字节 | md5 | 类别 |'
  echo '|------|------|-----|------|'
  for f in "$G"/*; do
    [ -f "$f" ] || continue
    b=$(basename "$f")
    sz=$(stat -c%s "$f")
    m=$(md5sum "$f" | cut -c1-12)
    case "$b" in
      *.NPK) c=gfx ;;
      *.CIM) c=data/gfx ;;
      MSG.DAT|DMSG.DAT|SERIFU.DAT|YOUJUTU.DAT) c=text ;;
      *.DAT) c=data ;;
      *.PAT) c=font ;;
      *.EXE|*.OVL|*.COM|*.BAT|*.PUT) c=code ;;
      *.png|*.PNG) c=EXTRA-non-original ;;
      *) c=other ;;
    esac
    printf '| %s | %s | %s | %s |\n' "$b" "$sz" "$m" "$c"
  done
} > "$OUT"
echo "written: $OUT ($(wc -l < "$OUT") lines)"
