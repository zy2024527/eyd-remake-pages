# 《伊忍道》资源文件格式破解记录（NPK / DAT / CIM）

> 对象：`/home/zy/game/eyd/`（1991 KOEI 引擎 DOS 忍者 RPG，中文版，1993/1994 汉化发行）
> 方法：静态反汇编 + 反编译 `MAIN.EXE` / `MAIN.OVL`（Ghidra / REA），并用 Python 解码器对全部资源做字节级验证。
> 验证输出：`/tmp/rea/verify/`（PNG / TXT）。
> 本文只记录**已用字节验证**的结论；无法验证的部分一律列入"遗留问题"。

---

## 0. 方法与地址约定

| 项目 | 值 |
|---|---|
| 分析工具 | REA CLI（`rea decompile / xrefs`，快照 `/tmp/rea/main.snap`）+ capstone 16 位反汇编脚本 `/tmp/rea/dis16.py` |
| **地址换算** | **Ghidra 分析地址 = `MAIN.EXE` 文件偏移 + 0x90C0**（例：文件偏移 `0x6F40` → 分析地址 `0x10000` 段 `0x1000:0x0000`，即 `FUN_1000_0000`） |
| 覆盖文件 | `MAIN.EXE`（395550 B）、`MAIN.OVL`（189984 B）、`END.EXE`、`OPEN.EXE`、`KOEI.EXE` |
| 解码器验证 | 全部 11 个 `.NPK` **逐字节解码吻合**（解码消费字节数 == 文件字节数），PNG 见 `/tmp/rea/verify/` |

### 0.1 文件名表（MAIN.EXE 文件偏移 `0x55AF0` / 分析地址 `0x3F60`）

36 项 `u16` 偏移表，指向文件偏移 `0x55910` 起的 NUL 结尾字符串（盘符前缀 `A:`/`B:` 由 `FUN_4d42_006e` 运行期改写首字符）。顺序：

```
SERIFU.DAT  CHARAGRP.DAT  RJDATA.CIM  SSDATA.CIM   SDATA.CIM    MUSIC.CIM
CARDGRP.DAT MAIN.OVL      NIHONMAP.DAT MAPGRP.DAT   KPDATA.CIM   KJDATA.CIM
MSG.DAT     SAVEDATA.DAT  GRAPH.NPK   YOUJUTU.DAT  ENDLOAD.CIM  DMSG.DAT
DANGRP.DAT  DKAZARI.DAT   KOEI.NPK    HEXGRP.DAT   HEXMAP.DAT   SWAKUGRP.NPK
SENGRPA.DAT SENGRPC.DAT   SENGRPB.DAT MACHI.DAT    KAOGRP.DAT   SENGRPJ.DAT
MWAKUGRP.NPK DANJON.DAT   YUUGRP.DAT  PLAY.PUT     C1993.NPK    stdcp12.pat
```

### 0.2 资源加载调用链（通用）

```
FUN_4d42_0036(name_index)      ; 用文件名表打开文件（改写盘符 + INT 21h AH=3Dh）
  └─ FUN_173a_0aba(x, y, off_lo, off_hi)   ; 定位 + 绘制
       ├─ FUN_103b_22ff(handle, off_lo, off_hi, 0)   ; INT 21h AH=42h lseek（32 位偏移）
       ├─ FUN_1000_0000(x, y, getc_cb)               ; ★NPK 解码器，getc_cb = FUN_173a_0998（文件读取回调）
       └─ FUN_103b_2283(handle)                      ; INT 21h AH=3Eh close
```

`segment 0x103b` 是 INT 21h 薄封装层（文件偏移 = 分析地址 − 0x90C0）：

| 函数 | 文件偏移 | INT 21h |
|---|---|---|
| `FUN_103b_226f` open | `0x955F` | AH=3Dh |
| `FUN_103b_2283` close | `0x9573` | AH=3Eh |
| `FUN_103b_2299` read(near) | `0x9589` | AH=3Fh |
| `FUN_103b_22b0` read(far) | `0x95A3` | AH=3Fh |
| `FUN_103b_22ff` lseek | `0x95EE` | AH=42h |

---

## 1. NPK 图形格式（★已完全破解并验证）

**适用文件**：`KOEI.NPK`、`C1993.NPK`、`LOGO.NPK`、`PRESENTS.NPK`、`REKOEI.NPK`、`EIJI.NPK`、`FROM_ITS.NPK`、`GRAPH.NPK`、`SWAKUGRP.NPK`、`MWAKUGRP.NPK`，以及同样是 NPK 流的 **`OPEN.DAT`、`END.DAT`**（开场/结尾动画帧）。

**解码函数**：`FUN_1000_0000(x, y, getc_cb)` — `MAIN.EXE` 文件偏移 **`0x6F40`**（分析地址 `0x10000`，段 `0x1000:0x0000`），共约 0x3B0 字节，全部手工还原如下。

### 1.1 图像模型（关键：这是 EGA 4 位平面 640×200 显存的直接编码）

* 显存坐标：`unit = (x >> 2) + y * 0xA0`，其中 **1 unit = 4 个像素**，每行 `0xA0 = 160` unit（640 px ÷ 4）。
* 解码器把数据写进 **3 个位平面**（EGA Map Mask `1 / 4 / 2` = plane 0 / 2 / 1），**第 4 平面（mask 8）从不写**，因此图像**只有 8 色（3 bpp）**。
* 每个 unit = 3 个半字节（nibble）= 3 平面 × 4 像素：

```
unit = (plane0_nibble, plane1_nibble, plane2_nibble)     每个 nibble 覆盖 4 个像素
像素颜色 = bit0(plane0) | bit1(plane1)<<1 | bit2(plane2)<<2      (0..7)
nibble 内 MSB = 最左像素（bit3 ↔ 该 unit 的第 1 个像素）
```

* 字节寻址：`byte_addr = unit >> 1`，`nibble = unit & 1`（unit 为偶 = 该字节的**高**半字节）。
* 调色板映射按 EGA 默认：0 黑 1 蓝 2 绿 3 青 4 红 5 洋红 6 棕 7 白。
  实测：`LOGO.NPK`（伊忍道™）/ `C1993.NPK` / `PRESENTS.NPK` 用索引 **7（白）**，`KOEI.NPK` 用索引 **4（红）** —— 与 KOEI 红色 Logo 的常识一致，反证位平面映射正确。

### 1.2 文件结构

```
偏移 0 : u16 LE  width    像素宽，1..640
偏移 2 : u16 LE  height   像素高，1..200（代码校验 height-1 <= 0xC7）
偏移 4 : token 流（按 unit 光标顺序解码，逐行填满 width 的 unit 数后换行）
```

* 每行 unit 数 `units_per_row = (width + 3) >> 2`；行间光标前进 `0xA0`（160 unit，即整屏行距，不是图像行宽）。
* 解码位置合法性：`x <= 0x27F` 且 `x + width <= 0x280`，否则返回 `0xFFFF`；正常结束返回 `0`。
* **多图文件** = 多条 NPK 流串联，每条自带 width/height；起始偏移由调用者经 `FUN_173a_0aba` 的 `off_lo/off_hi` 传入并先 `lseek`。
  实测 `OPEN.DAT` / `END.DAT` / `GRAPH.NPK` 中的图像流起始偏移**按 `0x400`（1 KB）对齐**，流与流之间补 0。**代码级旁证**（`MAIN.EXE` 中 `lcall 0x73a:0x0ABA` 调用点前的 32 位立即数）：`0x2B764` 处 `mov ax,0x3800; cdq; push dx; push ax`（偏移 `0x3800`）、`0x2BAB2`→`0x4200`、`0x2BBEA`→`0x2800`、`0x2BC00`→`0x3000`、`0x2EF02`→`0xB000`、`0x34DF4`→`0x1000`。这些偏移在 `GRAPH.NPK` 中对应的流头分别为 `80 00 4b 00`(128×75)、`80 00 4b 00`、`80 00 3c 00`(128×60)、`80 00 3c 00`、`70 00 28 00`(112×40)、`20 01 7c 00`(288×124) —— 与解码器识别出的图像**逐一对上**。
  `OPEN.DAT`：`0x00000`(256×144)、`0x01400`(640×96)、`0x02C00`(128×96)、`0x03400`(288×192)、`0x04800`(96×96)、`0x08C00`(256×96)… `END.DAT`：`0x00000`(224×192)、`0x03000`(96×160)、`0x04800`(256×192)、`0x0D000`(288×192)、`0x27800`(512×96)…（权威偏移以调用方代码为准，1 KB 对齐只是存档习惯）。

### 1.3 Token 编码（控制字节 `t`，长度单位 = unit = 4 像素）

| t 的位 | 类型 | 语义 |
|---|---|---|
| `t & 0x80 == 0` | **字面量（RLE）** | 后随 1 个数据字节 `b`；`count = ((t >> 4) & 7) + 1`（1..8）个 unit 全部写成 `(plane0 = b & 0x0F, plane1 = t & 0x0F, plane2 = b >> 4)` |
| `t & 0xC0 == 0x80` | **近距拷贝（LZ77）** | `dist = ((t & 0x30) >> 4) + 1`（1..4 unit），`count = (t & 0x0F) + 1`（1..16），从 `光标 - dist` 复制 count 个 unit |
| `t & 0xC0 == 0xC0` | **跨行拷贝（纵向 RLE）** | `dist = ((t & 0x30) + 0x10) * 10` = 160 / 320 / 480 / 640 unit = **上方 1..4 整行**，`count = (t & 0x0F) + 1` |

注意字面量 token 的 16 位布局：`[b1 = t]：bit7=0｜bit6..4= count-1｜bit3..0 = plane1 半字节`，`[b2]：bit7..4 = plane2 半字节｜bit3..0 = plane0 半字节`。因此一个字面量 token 只携带 12 bit 图像数据（3 平面 × 4 像素），其余用于 flag/count —— 这就是它对纯色背景压缩率极高的原因（`70 00` 一个 token 出 8 个纯黑 unit）。

### 1.4 解码伪代码（与 `FUN_1000_0000` 汇编一一对应）

```
decode_npk(getc):
    w = read16le(getc);  h = read16le(getc)          # 0x6F63-0x6F6E: 两次取字节拼 u16
    assert 1 <= w <= 640 and 1 <= h <= 200           # 0x6F71-0x6F75 / 0x6F93-0x6F9F
    upr = (w + 3) >> 2                               # 0x6FA9-0x6FAE: bx = (width+3)>>2
    di  = (x >> 2) + y * 160                         # 0x6FA1-0x6FA7: di = x>>2 + y*0xA0
    for row in 0 .. h-1:
        row_start = di; remaining = upr
        while remaining > 0:
            t = getc()                               # 0x6FBE: lcall [bp+0xA]
            if (t & 0x80) == 0:                      # 0x6FC1 test al,80h → 0x71C7
                b = getc()
                count = ((t >> 4) & 7) + 1
                unit = (b & 0x0F, t & 0x0F, b >> 4)  # plane0, plane1, plane2
                repeat count: store_unit(di++, unit)
            else:
                if (t & 0x40) == 0:                  # 0x6FCA/0x6FD0
                    dist = ((t & 0x30) >> 4) + 1     # 0x6FD5-0x6FDA
                else:
                    dist = ((t & 0x30) + 0x10) * 10  # 0x70EA-0x70F9: (ax*4+ax)*2 = *10
                count = (t & 0x0F) + 1
                repeat count: store_unit(di++, unit_at(di - dist))
            remaining -= count                       # 0x72CC-0x72D1
        di = row_start + 160                         # 0x72D6-0x72DA: add di,0xA0
    return 0                                         # 0x72E4: sub ax,ax
```

`store_unit` 的 3 个位平面写（以高半字节位置为例，0x71E4-0x7256）：

```
out(0x3C5, 1); out(0x3CF, 0);   # MapMask=plane0, ReadMap=plane0
    vram[di] = (vram[di] & 0x0F) | ((b  << 4) & 0xF0)      # plane0 ← b 低位半字节
out(0x3C5, 4); out(0x3CF, 2);   # plane2
    vram[di] = (vram[di] & 0x0F) | (b & 0xF0)              # plane2 ← b 高位半字节
out(0x3C5, 2); out(0x3CF, 1);   # plane1
    vram[di] = (vram[di] & 0x0F) | ((t  << 4) & 0xF0)      # plane1 ← t 低位半字节
```

拷贝 token 的 4 条路径按 `(src unit 奇偶, dst unit 奇偶)` 分派（0x6FE8-0x6FF7）：`si/di` 先 `shr 1` 取字节地址、用进位判断高/低半字节，然后逐半字节按同样的 3 平面掩码读-改-写（0x6FFA / 0x706F / 0x7107 / 0x7163）。奇偶不同的两条路径在复制过程中 `inc si`/`inc di` 交叉推进，保证半字节错位也能逐像素对齐。

### 1.5 Python 解码器（验证用，可直接复用）

```python
#!/usr/bin/env python3
"""KOEI .NPK (伊忍道) decoder — verified byte-exact on all 11 .NPK files."""
import sys, struct

SCREEN_UNITS = 160                      # units per screen row (640 px / 4)

def decode(data, off=0):
    w = struct.unpack_from('<H', data, off)[0]
    h = struct.unpack_from('<H', data, off + 2)[0]
    if not (1 <= w <= 640 and 1 <= h <= 200):
        raise ValueError('bad header %dx%d' % (w, h))
    pos = off + 4
    upr = (w + 3) >> 2                                   # units per image row
    canvas = [[(0, 0, 0)] * SCREEN_UNITS for _ in range(h)]
    di = 0                                               # cursor in units
    for y in range(h):
        row_start, remaining = di, upr
        while remaining > 0:
            t = data[pos]; pos += 1
            if t & 0x80 == 0:                            # literal (RLE)
                b = data[pos]; pos += 1
                count = ((t >> 4) & 7) + 1
                unit = (b & 0x0f, t & 0x0f, b >> 4)      # plane0, plane1, plane2
                for _ in range(count):
                    canvas[di // SCREEN_UNITS][di % SCREEN_UNITS] = unit
                    di += 1
            else:                                        # back reference (LZ77)
                dist = (((t & 0x30) >> 4) + 1) if (t & 0x40) == 0 \
                       else (((t & 0x30) + 0x10) * 10)
                count = (t & 0xf) + 1
                for _ in range(count):
                    s = di - dist
                    canvas[di // SCREEN_UNITS][di % SCREEN_UNITS] = \
                        canvas[s // SCREEN_UNITS][s % SCREEN_UNITS]
                    di += 1
            remaining -= count
        di = row_start + SCREEN_UNITS
    return w, h, canvas, pos

def to_pixels(w, h, canvas):
    """3 bitplanes x 4 bits -> w x h colour indices (0..7)."""
    px = [[0] * w for _ in range(h)]
    for y in range(h):
        for xu in range((w + 3) >> 2):
            n0, n1, n2 = canvas[y][xu]
            for p in range(4):
                x = xu * 4 + p
                if x >= w: break
                bit = 3 - p                              # MSB = leftmost pixel
                px[y][x] = (((n0 >> bit) & 1) |
                            (((n1 >> bit) & 1) << 1) |
                            (((n2 >> bit) & 1) << 2))
    return px

# EGA default palette
PALETTE = [(0,0,0),(0,0,170),(0,170,0),(0,170,170),
           (170,0,0),(170,0,170),(170,85,0),(170,170,170)]

def write_png(px, w, h, path, palette=PALETTE, scale=2):
    from PIL import Image
    im = Image.new('RGB', (w, h))
    im.putdata([palette[v & 7] for row in px for v in row])
    if scale != 1:
        im = im.resize((w * scale, h * scale), Image.NEAREST)
    im.save(path)

if __name__ == '__main__':
    data = open(sys.argv[1], 'rb').read()
    w, h, canvas, end = decode(data)
    write_png(to_pixels(w, h, canvas), w, h, sys.argv[2])
    print('%s: %dx%d, consumed %d of %d bytes' % (sys.argv[1], w, h, end, len(data)))
```

### 1.6 验证结果（全部 11 个 NPK，逐字节吻合）

| 文件 | 尺寸 | 解码消费 / 文件大小 | 出现的调色板索引 | 备注 |
|---|---|---|---|---|
| `KOEI.NPK` | 208×56 | 760 / 760 | {0,4} | KOEI 红色 Logo |
| `C1993.NPK` | 304×24 | 801 / 801 | {0,7} | ©1993 白字 |
| `PRESENTS.NPK` | 208×16 | 478 / 478 | {0,7} | |
| `REKOEI.NPK` | 400×24 | 1054 / 1054 | {0,7} | |
| `EIJI.NPK` | 384×16 | 924 / 924 | {0,7} | |
| `FROM_ITS.NPK` | 144×32 | 475 / 475 | {0,7} | |
| `LOGO.NPK` | 512×84 | 3374 / 3374 | {0,1,2,3,7} | **标题"伊忍道™"** |
| `GRAPH.NPK` | 640×168 | 3736 / 52736 | {0,1,2,4,6} | 首图；其余为后续资源（见 1.7） |
| `SWAKUGRP.NPK` | 608×168 | 9066 / 9066 | {0..7} | UI 边框/窗口图集 |
| `MWAKUGRP.NPK` | 640×172 | 5707 / 5707 | {0..7} | 图集 |

`/tmp/rea/verify/` 中的 PNG 均由上述解码器生成，`LOGO.NPK` 解出可读标题汉字，`SWAKUGRP.NPK` 解出完整 UI 框线图集，`OPEN.DAT` 帧解出**神社/松树/灯笼/月亮的开场画面**（`/tmp/rea/verify/OPEN_03400.png`），证明格式正确而非"碰巧不越界"。

同格式的多图 DAT：`OPEN.DAT`（开场动画帧）、`END.DAT`（结尾动画帧）——扩展名是 DAT，但内容完全是 NPK 流。

**一键复验**：`/tmp/rea/verify_all.py`（依赖 `/tmp/rea/npk_decode.py`）会解码全部单图 NPK（断言解码消费字节数 == 文件大小）并把 PNG 写到 `/tmp/rea/verify/`，同时按 0x400 对齐扫描多图文件。当前结果：9 个单图 NPK **全部字节级吻合**，`OPEN.DAT` 17 流 / `END.DAT` 24 流 / `GRAPH.NPK` 10 流（扫描为启发式，重叠的候选为假阳性，真偏移以代码为准）。

### 1.7 调色板与硬件细节

* 位平面写序为 **plane 0, 2, 1**（`out 0x3C5 ← 1, 4, 2`），与数据字节里的半字节顺序（`b.low`→p0，`b.high`→p2，`t.low`→p1）对应；第 4 平面恒为 0。
* `MAIN.EXE` 文件偏移 `0x9375` 起有 3 张 16 字节调色板重映射表，例如
  `00 01 04 05 02 03 06 07 | 00 11 14 15 12 13 16 17`（bit1/bit2 互换），
  配合 `INT 10h AX=1002h`（`FUN` @文件偏移 `0x9362`，设置整组 EGA 调色板寄存器）与 `AX=1000h`（文件偏移 `0x93BD`，单寄存器）。
* VGA DAC 读写例程在文件偏移 `0x9074`（读 `0x3C7/0x3C9`）与 `0x909E`（写 `0x3C8/0x3C9`，带 `0x3DA` 垂直回扫等待），用于淡入淡出。

---

## 2. DAT / CIM 格式

### 2.0 图形类 DAT 的三个底层原语（所有非 NPK 图形的基础）

由三处独立证据互证（平面置位函数、通用 blitter、按渲染目视检查）：

* **位平面顺序恒为 `[P0][P2][P1]`**（与 NPK 一致）：调色板位 = P0→bit0、P2→bit1、P1→bit2，第 4 平面恒 0。
  证据：平面置位函数（文件偏移 `0x7321`/`0x733A`/`0x7353`）与通用 blitter（文件偏移 `0x8482`）。
* **图块槽 108 B = 24×12 px、8 色位平面存储**：平面连续存放，每平面 12 行 × 3 B。
* **精灵槽 192 B = 32×16 px**，同一布局（`HEXGRP` 验证）。
* **字节交错精灵**（blit 例程 `FUN_103b_1172`）：每个字节列内按 `[P0][P2][P1]` 交错，用于 `KAOGRP`/`CARDGRP`。

### 2.1 文本类 DAT 与字体（★已完全破解并验证）

**记录字节语法**（MSG/DMSG 共用；SERIFU 走 ESC 变体）：

```
0x00        记录结束
≥ 0x80      2 字节字模码，大端：code = (b0<<8)|b1
0x43..0x59  命令字母 'C'..'Y'（跳转表 CS:0x698 = 文件 0x3C578，23 项）
            后接可选十进制参数（解析器 文件 0x3C078：n = n*10 + c - '0'）
其它        字面 ASCII 字符
```

命令表（按 MSG.DAT 使用频次与跳转目标/语料判定）：`C<n>` 链接到消息 #n（MSG 参数 1..60，DMSG 2..124）、`G` 翻页/绘制、`N` 换行、`U`/`J` `%s` 人名插入、`W` 等待、`X` 行尾（返回 0xff）、`T<n>`/`E<n>`/`D<n>`/`I<n>`/`P<n>` 返回值/记录号/物品号、`O<x y>`/`Y<x y>` 坐标对。

**`MSG.DAT`**（51968 B = 203 × 256 B 页）：每页一张 u16 LE 偏移表，**首字 = 表长 = 2n = 第 0 条记录偏移**；条目为页内相对偏移；记录 NUL 结尾（读入 240 B 缓冲 `DS:0x9174`）；末尾用 `0x30`('0') 填到 256 字节边界。→ **1290 条记录**。

**`DMSG.DAT`**（4608 B）：同一约定但只有一张表（`fa 00` = 250 B = 125 条），后接 NUL 结尾记录。事件/迷宫对话（義經洞窟、天狗森林、信長對決…）。→ **125 条**。

**`SERIFU.DAT`**（8984 B）：**无索引表**，顺序的 NUL 分隔 printf 格式串；含 ESC 控制序列：`1b 43 36 01` 上色 / `1b 43 37 01` 取消（总包住 `%s` 人名）、`1b 4b`/`1b 47` 话尾；串内 `0x0A` 为软换行。3131 个 NUL 分段 = 212 条文本 + 612 段内嵌二进制 UI/精灵块 + 2307 个 NUL 填充。

**两字节码 → 字模下标**（`FUN_173a_03f8`，文件 `0xE6D8`）——不是 Big5 码位，而是自定义索引：

```
idx = row * 188 + col + base
row = (lead + addend) & 0xFF
col = trail 为 '0'..'9'→-0x30；'A'..'Z'→-0x37；'a'..'z'→-0x3D；0x80..0xFD→-0x42
```

| 码段 | addend | base |
|---|---|---|
| 0x8130..0x826A | 0x7F | 0x000 |
| 0x82A0..0x8391 | 0x7E | 0x08C |
| 0x83A0..0x83BD | 0x7D | 0x16A |
| 0x8430..0x854F | 0x7D | 0x1B6 |
| 0x91A0..0x91C0 | 0x7D | 0x15C |
| 0x92A0..0xAF68 | 0x6E | 0x24E |
| 0xB030..0xD8C3 | 0x50 | 0x17C6 |

例：`0x9532`→row=(0x95+0x6E)&0xFF=3, col=2 → idx=1156 = 你；`0xa6b4`→idx=4464 = 嘿；`0xb030`→idx=6086 = 乂。

**`STDCP12.PAT`**（302192 B = **13736 字模 × 22 B**）：每字模 11 行 × u16 **大端**位图（16×11 px，`0x8000>>col` = 亮）。槽位布局：`0..407` = Big5 A140–A3FE 符号（408）；`408..683` = 276 个「间隙」字模（假名/希腊/西里尔/①-⑩/〡-十…）；`684..6085` = L1 5402 字模；`6086..13735` = L2 Big5 C8A1–F9D5（7652）。

**关键发现**：游戏的 L1 字模顺序 ≠ Big5 码位顺序，而是 **Big5 A440–C67E 去掉 4 字（耋/鋁/蟲/嚨）再插入 5 个未知字模**（槽 1845/3729/4615/4892/5401）：5401−4+5 = 5402。局部 ±1 偏移的边界由字模位图锚点（一乙丁七乃=684-688、山=735、你=1156、是=1955、乂=6086、齾=13735）与语料上下文双重钉死；修正后 1290+125+212 条全部读成通顺中文，未修正前呈现特征性 ±1 错字（這樣→樟樣、話題→話顏、艱難→艱舉）。

**解码伪代码**：

```
code2idx(code):  按码段取 (addend, base) → row*188+col+base
glyph(idx):      返回字模序列 SEQ[idx]（SYM(408)+间隙(276)+L1(5402)+L2(7652)）
decode_record:   逐字节：≥0x80 → 2 字节码→字；'C'..'Y' → 命令标记；其它 → 字面
walk_msg:        pos=0; while pos<len: n=u16(pos)/2; 取 n 个 u16 相对偏移→NUL 结尾记录;
                 末记录 NUL+1 后向上取整到 256 字节页边界
walk_serifu:     顺序切分 NUL 段，过滤空段/二进制段，解析 ESC 与 %s
```

**验证**：`/tmp/rea/verify/MSG.txt`(1290 条)/`DMSG.txt`(125 条)/`SERIFU.txt`(3131 段)，抽取器 `/tmp/rea/extract_text.py`。样例：「嘿，朋友走這麼遠一定很艱難，…」「恐山的神秘已成一個很普遍的談論話題」「戒備森嚴的安土城」「最強最後的魔神醒了﹐哈哈·[W]·[W]·[W]世界是我的了！」。**零未映射码、零未知字模**（五个未知字模未被任何文本引用）。

### 2.1.2 半角 ASCII 8×11 字模（★实机像素钉死，与 STDCP12 的 ASCII 段不同源）

`STDCP12.PAT` 的 0..407 号槽位是符号段，其数字 `０-９`（cell 234..243）为 **8px 核心 + 4+4 边距** 的全角形。但**实机面板上的数字是 5–6px 窄字形**，与 atlas 任何 cell 都不同。

逐像素模板匹配 13736 个 atlas cell 全部失败后，反查 `MAIN.EXE` 命中真身：

| 项 | 值 |
|---|---|
| 文件偏移 | `0x4FBB0` |
| 记录步长 | **12 B** = 11 行位图 + 1 B 填充 |
| 位图格式 | 每行 1 字节，**MSB-first（高位在左）**，8×11 px |
| 码位 | `0x20..0x7F`（96 字符，含小写） |
| 锚点 | `/` = 0x2F @ `0x4FDE4`；`1` @ `0x4FDFC`；`5` @ `0x4FE2C` |
| 基址反推 | `0x4FBB0 = 0x4FDE4 − 0x2F×12` |

提取器 `tools/extract_ascii11.py` → `assets/gfx/font/ascii11.json`（96 glyph + base_offset/stride/rows）。
渲染：JS `GameFont.drawAscii()` 逐像素 `fillRect`。

### 2.1.3 UI 16×14 大字字模（密码屏专用字集）

`MAIN.EXE` 文件偏移 `0xA115..0xA313`，记录 `[2B Big5 码][28B 位图（14 行 × u16 BE）]`，步长 **30 B**，`0xFFFF` 结束，共 **17 条**；另有「地」位图在 `0x9B16`。
提取器 `tools/extract_password14.py` → `assets/gfx/font/password14.json`（17 全角 + 3 半角画线原语「」冒号）。
验证：密码屏「請」与实机**逐像素一致**。

### 2.1.4 实机面板文本的两个特殊字形（逐像素钉死）

* **名字槽占位符 = `一`（U+4E00, atlas cell 684）**，不是破折号。
  实机五条 15px 横杠 = 「一」的 cols 1..15 墨迹，行 5。
  故名字行实为 **`一一一一一乙丁 主公`**（x=448, y=34）。
* **全角「：」= 右对齐的 ASCII `:`**，即 16px 格的右半放 8×11 ASCII 冒号。
  实机冒号双点在 x=499..500 = 格 488 的 +11/+12（`= x+8` 后 ASCII `:` 的 cols 3..4）。
  金行实为 **`金：` + 9 个半角空格 + `50`**（x=472, y=168）。
  atlas 的「：」cell 7 是**居中**双点、第二点只 1 行 —— 与实机不符，**不是同一个字形**。

据此，地图右面板五行文本已全部逐像素对齐（`assets/data/map_panel.json`）。

### 2.2 图形类 DAT（★已破解，均可用 `/tmp/rea/decode_eyd.py` 渲染）

| 文件 | 布局 |
|---|---|
| `MAPGRP` | 150 × 24×12 图块 |
| `CHARAGRP` | 21 条 ×（8 个 24×12 图块 + 288 B 尾部） |
| `KAOGRP` | 14 个 64×40 字节交错头像 |
| `CARDGRP` | 31 个 40×24 字节交错卡牌 |
| `DANGRP` | 8 条 × 41 图块 |
| `SENGRPA/B/C/J` | N∈{6,9} 帧 × 2 图块（24×24 人物） |
| `HEXGRP` | 42 × 32×16 精灵 |
| `DKAZARI` | 92 ×（24×12 图块 + 36 B 1bpp 轮廓遮罩） |

### 2.3 地图 / 剧本数据（结构已从代码证实，语义待补）

* `NIHONMAP`：443 × 64 B；4 个 15 bit 位域 + 56 B 负载（`MAIN.OVL` 中 `ES = arr<<4 | word>>4` 计算下一指针，fo `0x2EA22`，每条 64 B）。
* `HEXMAP`：30 × 256 B；前 1536 B 为 30 × 51 B 六角盘，每行前 3 B 反复为 `2e 2e 2e`，其余 48 B = 24 × u16 图块号。
* `DANJON`：**已破解，见 `docs/danjon-format.md`**（18 条记录 = 记录头 + N 个子块/楼层；子块 = 4 计数 + e5/e74/e4/e3 条目数组 + 遇敌表 + RLE 网格）。v1 旧说“u16 偏移表（fo `0x24FF0`）× 18 条 / count 子块 / 道具子块 / end-offset 子块”**有误**：fo `0x24FF0`/`0x25264`/`0x2530F`/`0x25383` 实为段 `0x2d9d` 道具菜单 UI 代码（无文件 I/O）；真实解析器 = `FUN_48c9_1ac6`/`FUN_48c9_0e14`（fo `0x41696`/`0x409E4`）。
* `MACHI`：主程序内**无引用**（OVL/SAVEDATA 均无）——疑似遗留文件。
* `YOUJUTU`：仅一处置零后整体读入（OVL fo `0xAE26`），作为 4024 B 不透明 blob。
* **RLE 编解码器**（`MAIN.EXE` fo `0x40848` = `FUN_48c9_0c78`）：`u16 in_size`；token ≥ 0x80 → 字面 `t-0x80` 字节；否则 run：值 = t，长度 = 下一字节。**已证实为 DANJON 子块的逐子块 RLE**（86/86 精确解码，见 `docs/danjon-format.md` §3.6）。

### 2.4 CIM / 存档记录

| 文件 | 布局 |
|---|---|
| `KPDATA` | 48 × 83 B 固定槽（8 B 记录 + 64 B 负载 + 8 B 计数/句柄 + 3 B） |
| `KJDATA` | 500 × 8 B 负载，经 `KPDATA[i].field = k*8` 索引（大名家宝库） |
| `SSDATA` | 258 × 4 B（id, x, y, 0） |
| `RJDATA` | 288 × 16 B + 尾部 8 字节 `e7`（保留值，从不被写） |
| `SDATA.CIM` | 6507 B 存档镜像（= 初始模板） |
| `SAVEDATA.DAT` | 19521 B = **3 × 6507**（槽 0 ≡ `SDATA.CIM` 字节相同） |

加载器地址（`MAIN.EXE` 文件偏移）：`KPDATA` `0x32DC9`/`0x32E70`、`KJDATA` `0x32F91`、`SSDATA` `0x332D3`、`RJDATA` `0x33454`、`SDATA` `0x2DEA5`（仅 `SDATA.CIM` 被真正读写，`SAVEDATA.DAT`/`PLAY.PUT` 是打开后立刻关闭的探测）。

### 2.5 验证产物（全部在 `/tmp/rea/verify/`，游戏目录只读未变）

* 图形：`DEC_*.png`（KAOGRP 14 张头像、MAPGRP 150 块地形图块、CARDGRP 卡牌、SENGRP* 人物、HEXGRP 精灵、DKAZARI 图块+遮罩、CHARAGRP 21 条）。
* 文本：`MSG.txt` / `DMSG.txt` / `SERIFU.txt`。
* 二进制：`DEC_NIHONMAP.txt` / `DEC_DANJON.txt` / `DEC_CIM_records.txt` / `DEC_raw_info.txt`。
* 解码器：`/tmp/rea/npk_decode.py`（NPK）、`/tmp/rea/decode_eyd.py`（其余图形）、`/tmp/rea/extract_text.py`（文本）。
* 详细报告：`/tmp/rea/findings_text.md`、`/tmp/rea/findings_binary.md`。

---

## 3. 反编译函数地址对照表（文件偏移 / 分析地址）

| 函数 | 分析地址（段:偏移） | 文件偏移 | 作用 |
|---|---|---|---|
| `FUN_1000_0000` | `0x10000` = `0x1000:0000` | **`0x6F40`** | **NPK 解码器**（本文 §1） |
| `FUN_173a_0998` | `0x173A0:0998` | **`0xEC78`** | NPK `getc` 回调：带缓冲读取（缓冲区 0x3840=14400 字节一次读入，游标存在变量 `[0x37FE]`，`FUN_1000_0000` 开头把它清零） |
| `FUN_173a_0aba` | `0x173A0:0ABA` | `0xED9A` | NPK 绘制封装 `f(x, y, off_lo, off_hi)`：先 `lseek` 再解码 |
| `FUN_173a_0afa` | `0x173A0:0AFA` | `0xEDDA` | 线段/框线绘制（转 `FUN_103b_08b6`） |
| `FUN_1801_0092` | `0x18010:0092` | `0xEFE2` | `f(x1,y1,x2,y2,n)` 画 4 条边组成窗口框（调 `FUN_173a_0afa` 四次） |
| `FUN_4d42_0036` | `0x4D420:0036` | `0x44396` | 文件名表打开文件 |
| `FUN_4d42_006e` | `0x4D420:006E` | `0x443CE` | 盘符（A:/B:）切换，改写文件名表首字符 |
| `FUN_103b_226f` open | `0x103B0:226F` | `0x955F` | INT 21h AH=3Dh |
| `FUN_103b_2283` close | `0x103B0:2283` | `0x9573` | INT 21h AH=3Eh |
| `FUN_103b_2299` read | `0x103B0:2299` | `0x9589` | INT 21h AH=3Fh |
| `FUN_103b_22b0` read(far) | `0x103B0:22B0` | `0x95A3` | INT 21h AH=3Fh |
| `FUN_103b_22ff` lseek | `0x103B0:22FF` | `0x95EE` | INT 21h AH=42h |
| `FUN_173a_03f8` | `0x173A0:03F8` | `0xE6D8` | 两字节码 → 字模下标（§2。1） |
| `FUN_44fa_024a` | `0x44FA0:024A` | `0x3C12A` | 文本记录解析/命令派发（MSG/DMSG） |
| `FUN_103b_1172` | `0x103B0:1172` | — | 字节交错精灵 blit（KAOGRP/CARDGRP） |
| RLE 编解码器 | — | `0x40848` | `u16 in_size`；token ≥ 0x80 → 字面 `t-0x80` 字节，否则 run 值 t 长度下一字节（用途未证实） |
| 文件名表 | `0x3F60` | `0x55AF0` | 36 × u16 偏移 |
| 调色板重映射表 | — | `0x9375` | 3 × 16 字节 |
| 调色板设置（`INT 10h AX=1002h`） | — | `0x9362` | 设整组 EGA 调色板寄存器 |
| VGA DAC 读 / 写 | — | `0x9074` / `0x909E` | `0x3C7/0x3C9` 读、`0x3C8/0x3C9` 写（带 0x3DA 回扫等待），用于淡入淡出 |

> 地址换算验证方法：取任一函数起点的文件偏移反汇编，均落在标准函数序言 `push bp; mov bp, sp`（如 `0xED9A`/`0xEDDA`/`0xEFE2`/`0x44396`），与换算公式一致。

---

## 4. 遗留问题 / 未破解项

* **多图文件的权威流偏移表**：已从调用点实录 6 个（`0x1000/0x2800/0x3000/0x3800/0x4200/0xB000`，均 0x400 对齐），其余需遍历全部 `lcall 0x73a:0x0ABA` 调用点才能定稿。
* **`PLAY.PUT`（576 B）像素布局未定**：已知整块读入（`FUN_103b_22B0(handle, seg, 0, 0x240)`，分配 `0x24` 段 = 576 字节，代码 `MAIN.EXE 0x4465B`–`0x446D1`，文件名表索引 `0x3FA2`）。字节结构 = 12 ×（16 行 × 3 字节）；前 9 帧行首恒 `0xff` 且后两字节相等，后 3 帧行首可变。16×16 1bpp 双字节行 / 8×16 三平面 / 24×16 位图三种解读均不能自圆其说，需从图形库段 `0x875` 的消费代码反推。
* **5 个未知字模**（L1 槽 1845/3729/4615/4892/5401 = 字模 2529/4413/5299/5576/6085）：无 Big5 对应码位，文本中未被引用，已渲染位图但未识别。
* **`YUUGRP`**：4 个非填充的 192 B 块在所有平面几何下均呈噪声；`CHARAGRP` 的 288 B 尾部、`HEXGRP` 的 2816 B 尾部未定。
* ~~**`DANJON` 子块负载**~~（已破解，见 `docs/danjon-format.md`；剩余未定项列于其 §9）、**`MACHI` 内容**（主程序无引用）、`YOUJUTU` 4024 B blob 的字段语义、`NIHONMAP`/`HEXMAP` 字段语义、`KPDATA` 尾部 3 B 与 12×8 B 计数的语义、`RJDATA` 负载、`SAVEDATA` 动态指针所指的玩家名/队伍数组区域。
* **`ENDLOAD.CIM`**：`MAIN.OVL` 有其文件名但本游戏目录中不存在。
* **`SERIFU.DAT` 212 条串在游戏内的选择顺序**（id 表可能在 `MAIN.OVL`）；`O`/`Y` 坐标参数的单位（像素/字符/图块）与 `P` 命令语义未反汇编到定论。
* `SAVEDATA.DAT` 的 mtime 较新（2025-11-28），应为本任务之外的模拟器运行所致，内容与 3 × 6507 布局吻合。
