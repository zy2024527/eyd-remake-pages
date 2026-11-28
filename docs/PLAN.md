# 伊忍道 重制版 · 总体规划

目标:用 JS(HTML5 Canvas)在浏览器中完整重写《伊忍道》,原作资源全部提取归档。
执行原则:**小步走**——每步完成、验证、提交并 push 后再进行下一步。

## 阶段 A · 逆向与资源(第 1~5 步)

### 第 1 步:文件格式分析
- [ ] 破解 NPK 图形格式(头 6B:疑似 u16 w, u16 h, u16 flags;压缩/位平面未知)
- [ ] 破解 DAT 系列格式(MSG 偏移表+文本、DMSG 定长记录、SERIFU、CHARAGRP、MAPGRP、NIHONMAP、HEXMAP/HEXGRP、MACHI、DANJON、DANGRP、DKAZARI、KAOGRP、CARDGRP、YOUJUTU、SENGRPA~J)
- [ ] 破解 CIM 格式(RJDATA/KPDATA/KJDATA/SDATA/MUSIC/ENDLOAD)
- [ ] 方法:Ghidra/REA 反编译 MAIN.EXE + MAIN.OVL 的资源加载/解码例程(文件 I/O 在 INT 21h 0x9568/0x9595/0x3eb82 附近),配合运行时内存对照
- [ ] 产出:`docs/formats.md`(字节级规格 + 解码伪代码)

### 第 2 步:项目骨架
- [x] GitHub 私有仓库 `zy2024527/eyd-remake`
- [x] 目录骨架 js/ assets/ tools/ docs/
- [x] 本文档

### 第 3 步:资源提取工具
- [ ] `tools/extract_gfx.py`:NPK/图形 DAT/CIM → PNG + 调色板 JSON
- [ ] `tools/extract_text.py`:MSG/DMSG/SERIFU/YOUJUTU → JSON(Big5 系编码)
- [ ] `tools/extract_data.py`:地图/城镇/地牢/战斗数据 → JSON
- [ ] `tools/extract_audio.py`:MUSIC.CIM 等 → 原始/可播放格式
- [ ] 全部输出到 `assets/{gfx,text,data,audio}/`,分类归档

### 第 4 步:提取验证
- [ ] PNG 抽样与 DOSBox-X 运行截图对照(标题「伊忍道」、菜单、选字表)
- [ ] JSON 文本抽样通顺性核对
- [ ] 统计清单 `assets/MANIFEST.md`

### 第 5 步(JS 引擎起步,与阶段 B 重叠)
- [ ] Canvas 渲染层 + 资源加载器 + 输入映射

## 阶段 B · 浏览器重写(第 6~11 步)

### 第 6 步:最小闭环
- [ ] 标题画面「伊忍道」→ 密码屏(直接跳过校验)→ 主菜单(1.開始新的遊戲 2.讀檔進度檔案 3.製作進度檔案 執行甚麼?)
- [ ] 姓名输入(請選擇國字 8x7 选字表 + 前頁/後頁/結束)

### 第 7 步:地图场景
- [ ] 日本地图(NIHONMAP.DAT + MAPGRP.DAT)卷轴/移动/遇敌入口

### 第 8 步:城镇菜单
- [ ] 城镇(MACHI.DAT + CHARAGRP/KAOGRP)对话(SERIFU.DAT)与商店/宿屋等

### 第 9 步:地牢
- [ ] 地牢(DANJON/DANGRP/DKAZARI + HEXGRP/HEXMAP)第一人称/网格探索

### 第 10 步:战斗
- [ ] 战斗(CARDGRP + SENGRPA~J + YOUJUTU 妖术)

### 第 11 步:存档与部署
- [ ] 进度档案(制作/读檔,localStorage + 导出 JSON)
- [ ] GitHub Pages 部署

## 里程碑检查

| 步骤 | 验收标准 |
|------|----------|
| 1 | docs/formats.md 含 NPK 解码伪代码且实测解出至少 1 张图 |
| 3 | assets/ 四类目录齐、MANIFEST.md 统计与原文件数吻合 |
| 4 | 标题截图 vs 提取 PNG 色彩一致 |
| 6 | 浏览器可从标题走到姓名输入完成 |
| 11 | Pages 链接可玩、存档可导出导入 |
