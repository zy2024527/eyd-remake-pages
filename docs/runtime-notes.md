# 运行时观察(DOSBox-X)

原作在 DOSBox-X 下可完整运行。以下为启动流程实录(截图脚本:`magick import -window <winId>`,
注意:宿主是 Wayland+XWayland,`ffmpeg x11grab` 根窗口抓到的是覆盖在上面的微信窗口(死帧),
**必须按窗口 ID 抓**;`xdotool windowfocus --sync` 后发键才有效;退出必须 `kill -9`)。

## 启动流程

1. **标题画面**:黑底白色书法「伊忍道」™ + 小字副标(請按任意鍵),上方小 logo 动画
2. **密码屏**(KOEI Quadru-Lock 风格):「密碼: 請輸入正确密碼 「日水水」」
   - 直接回车/任意输入即可跳过(校验已失效)
3. **主菜单**:蓝底白字黄边框对话框:
   ```
   1.開始新的遊戲
   2.讀檔進度檔案
   3.製作進度檔案
   執行甚麼?
   ```
4. **姓名输入**:「請輸入姓名:」+「請選擇國字」选字表(8 列 × 7 行,
   底行末三格为 前頁/後頁/結束),黄色光标选字,选中字填入姓名框
5. 进入游戏(地图/城镇/地牢/战斗,详见逆向分析)

## UI 风格(重制版需还原)

- 分辨率:640×200/640×400 时代 VGA(窗口 1243×1471 为整数放大)
- 对话框:蓝色填充(约 #2233aa)+ 黄色边框 + 白字,黑底
- 菜单选中行:黄色反白
- 汉字用点阵字(游戏内嵌字形,STDCP12.PAT 为 Big5 字体补丁)

## 环境备忘

- DOSBox-X 2026.01.02,配置 `output=surface` 时窗口内容可被 `magick import -window` 抓到
- 启动命令:`dosbox-x -defaultdir /tmp/eydrun -conf mysurface.conf -c "mount a <game>" -c "mount b <game>" -c "mount c <game>" -c "c:" -c "koei"`
- 不加 `-defaultdir` 会弹 zenity 选目录对话框卡住启动
- 键盘投递:`xdotool windowraise <win>; xdotool windowfocus --sync <win>; xdotool key --clearmodifiers <key>`

## 姓名输入界面(实测细节)

- 「請輸入姓名:」+ 固定槽位姓名框(6 格,显示为 `—————`,已选字填入)
- 「請選擇國字」选字表:8 列 × 7 行;底行 = 曰/帀/干/升/也/**前頁**/**後頁**/**結束**
- 操作:方向键移动黄色光标,Return 选字填入姓名;選到 前頁/後頁 换字表页;結束 确认
- 注意:xdotool 注键偶发丢键(实测连发方向键×7 只走了 5 格),驱动脚本需逐键截图验证
- 截图判读:`magick import -window` 无延迟(双次截图 md5 一致),画面不变=真没变
