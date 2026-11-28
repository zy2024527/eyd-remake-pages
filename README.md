# 伊忍道(JS 重制版)

1991 年 KOEI 引擎 DOS 中文忍者 RPG《伊忍道》的浏览器 JavaScript 重写。

- 原作:`/home/zy/game/eyd`(MAIN.EXE + MAIN.OVL + NPK/DAT/CIM 资源)
- 目标:HTML5/Canvas + JS 在浏览器中原样重现,资源 100% 提取归档
- 路线图:[docs/PLAN.md](docs/PLAN.md)
- 格式分析:[docs/formats.md](docs/formats.md)(进行中:[formats-findings.md](docs/formats-findings.md))
- 运行时观察:[docs/runtime-notes.md](docs/runtime-notes.md)

## 目录

```
js/        浏览器重写的 JS 引擎与游戏代码
assets/    从原作提取的资源(gfx/ text/ data/ audio/ 分类归档)
tools/     资源提取与格式转换脚本(python3)
docs/      逆向分析文档、规划、格式规格
```

## 约定

- 每完成一步提交并 push,不堆积未提交工作
- 资源只通过 tools/ 提取(可重复生成),不手工摆放
- 开头的 Quadru-Lock 密码校验已失效(随便输入/回车可跳过),重制版直接跳过
