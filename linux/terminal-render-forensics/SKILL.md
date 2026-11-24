---
name: terminal-render-forensics
description: Use when terminal cursor/chars misalign or edits land wrong.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [terminal, cursor, rendering, tmux, konsole, wcwidth, forensics, debugging]
    related_skills: [visual-render-verification, linux-hardware-troubleshooting]
---

# Terminal Input Rendering Forensics

用户报"终端光标和实际位置对不上/回改命令最后都是错的"时的**取证与宽度测量**配方。
边界声明(2026-11 实案):一次排查中 7 组复现全部渲染正确而用户症状仍在,根因未定。
本 skill 只沉淀**验证有效的复现台与测量法**;"复现不出来"不等于"没问题"——
不要据此编根因结论,也不要写成修复工作流。

## When to Use

- 用户报终端光标错位、字符渲染偏移、"回改/召回命令后结果是错的"
- 任何 TUI 输入行的宽度/换行/重绘疑问需要渲染级证据时(bash、prompt_toolkit、Ink 输入框)
- 不适用于:纯显示输出的渲染校验(SVG/HTML/PDF 交付物 → visual-render-verification);
  IME 候选框位置问题(agent 侧无法模拟组字,只能给用户二分步骤)

## 0. 先问三件套再动手(可 clarify,超时就走证据路线)

1. 错位发生在哪个界面(Hermes 聊天输入框 / bash 命令行 / 其他 TUI)?
2. 什么输入下出现(中文/纯英文/没注意)?
3. 要一张**错位瞬间截图**(最直接证据)。

同时查环境:`grep PS1 ~/.bashrc`(颜色转义是否用 `\[ \]` 包裹)、`locale`(须 UTF-8)、
`echo $TERM $KONSOLE_VERSION`、Konsole 字体(`grep Font ~/.local/share/konsole/*.profile`)。

## 1. 可控复现台(tmux send-keys + capture-pane)

tmux 里逐层复现,每层 `capture-pane -p` 取真实渲染,与期望字符串比对:

```bash
tmux new-session -d -s t -x 100 -y 30 '<被测程序>'
tmux send-keys -t t -l 'echo 中文测试一二三四五六七八混合mixed内容'   # -l 字面输入,中文 OK
tmux send-keys -t t Left Left Left Left Left Left                    # 光标移动
tmux send-keys -t t -l 'XY'                                          # 插入
tmux capture-pane -t t -p | tail -3                                  # 期望: mXYixed
```

逐层覆盖清单(2026-11 全部实测通过、无错位):bash readline 短行/软换行、prompt_toolkit 裸
prompt() 短行/软换行/**Up 召回历史再编辑**、Hermes 输入框短行/跨换行/流式输出进行中编辑。
召回历史后编辑必须单独测——buffer 整体替换的光标复位是错位经典来源,现场打字测不出来。
Hermes 输入框复现直接 `tmux new 'hermes chat -Q'` 跑真 UI(注意它会在你的会话库留一个测试会话)。

## 2. 真终端仿真器截图 + 像素测量(tmux 全对后,差异只在这里)

tmux 全对时,嫌疑收窄到用户的真实终端模拟器、输入法、字体:

```bash
konsole --fullscreen -e <python 提示符脚本> &   # prompt(default=...) 光标停行尾
spectacle -b -n -o /tmp/shot.png                # KDE Wayland 截屏
```

像素测量(PIL,别肉眼估、别信 vision 的方位判断):
1. `lum > 120` 二值化 → 行带定位(行亮像素计数聚类)
2. 列投影切字形簇(间隙 ≥3px),**ASCII 字形间距定 cell 宽**(pitch),CJK 应为 2 cell
3. 光标 = 整格实心块(列内亮像素 ≥ 行高×0.85 的连续列段)
4. 与 wcwidth 网格比对:按字符宽度(ASCII=1、CJK=2、U+300C「」=2、歧义宽度如 α×±→=1)
   累加列位置,光标块左缘应 = 行首 + Σ宽×cell;偏差 = 每个宽度分歧字符 ±1 cell 累积

两个坑:
- **中文 OCR 不可靠**:tesseract eng 认不出 CJK,靠行内 ASCII 锚点(如行尾 `END`)定位目标行
- **窗口堆叠**:截屏可能拍到别的窗口(全屏强制覆盖);对行带 OCR 确认拍到测试行再测量

## 3. 复现全对时的剩余嫌疑分层(下一步动作,不是结论)

1. **输入法组字路径**(fcitx5):agent 侧无法模拟 IME 组字——让用户错位时切英文
   (Ctrl+空格)再回改一次,二分定位 IME 层
2. 特殊字符:emoji、ZWJ、组合符、扩展区汉字(wcwidth 与终端宽度分歧的真实来源)
3. 窗口 resize 后 COLUMNS 过期:`echo "COLUMNS=$COLUMNS stty=$(stty size)"` 对照

## 4. 交付纪律

- 复现不出 ≠ 修好了:报告"已排除项(带证据)+ 剩余嫌疑 + 请用户交错位瞬间截图",
  临时缓解给 `/redraw`(Hermes 输入区全量重绘)与 bash 侧 `Ctrl+L`
- 排查未收敛时**不要**把尝试序列写成可靠工作流;只沉淀取证/测量方法本身
- 取证脚本留工作区并注明只做了测量;清理 tmux 会话与测试窗口
