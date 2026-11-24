---
name: obsidian-callout-normalization
description: "Normalize callouts: MkDocs !!!/??? to Obsidian > [!type]."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [obsidian, callout, mkdocs, admonition, markdown, vault, normalization]
---

# Callout 语法规范化 (MkDocs admonition → Obsidian 标准)

## When to Use

笔记里出现 MkDocs Material 风格的 `!!! type "标题"` / `??? type "标题"`，或已是
Obsidian callout 但不规范（`>[!note]` 缺空格、正文行没加 `> ` 前缀、类型大小写
与标准不一致）。用户说法可能是「把不规范的 callback 全部规范化」（callback =
callout 的口语说法）。本 Wiki 中 `grep -rln '^!!!' --include='*.md'` 命中约
**84 个文件** —— 单文件做完后大概率有批量请求，按可复用脚本做，别手改。

## Step 0 — 先读标准文档，别自己定样式 (user correction)

动手前先读 **`~/Work/luosg/work/笔记/Setting/Docs/Usages/How-to-Use-Callout.md`**
（用户中断转换时的原话：标准 callout 参考 <此路径>）。类型名单、大小写、CSS
snippet 的映射都以它为准，不要凭口味选类型。现行要点：

- 大小写以该文档为准：`note/abstract/info` 小写；`Todo/Tip/Success/Question/
  Warning/Failure/Danger/Bug/Example/Quote` 首字母大写。Obsidian 渲染对大小写
  不敏感，但与标准一致才能让 CSS snippet 命中和后续 grep 对齐。
- 各类型有 alias（summary/hint/check/help/caution/fail/error/cite…），**用文档里的
  主名字**，别用 alias。
- 文档本身要求 callout 内分隔行写作 `> `（`>` + 一个空格，含尾随空格）——
  照抄标准，不要为了 lint 洁癖改成裸 `>`。

## 转换规则 (MkDocs → Obsidian)

| 源 (MkDocs) | 目标 (Obsidian) |
|---|---|
| `!!! note "标题"` | `> [!note] 标题`（引号是 MkDocs 定界符，丢弃） |
| `??? note "标题"` | `> [!note]- 标题`（`-` = 默认折叠，对应 `???`；`+` = 展开） |
| 正文缩进 4 空格 | 去掉 4 空格后**每行**加 `> ` 前缀 |
| 框内空行 | `> `（裸空行会终止 blockquote = 切断 callout） |
| `!!!` 与正文之间的分隔空行 | 删除（Obsidian 标题行与正文之间不能有空行） |
| 嵌套 `    !!! question "..."` | 递归处理后得 `> > [!Question] ...` |

## 结构陷阱

1. **围栏代码块内的 `!!!` 绝不能转。** 实例：`git add -p` 的 diff 示例里
   `+!!! question "比较差异"` 是被引用的原文素材。转换必须跟踪 ```/~~~ 围栏状态
   （开闭按围栏字符种类 + 长度 ≥ 配对），fence 内原样保留。
2. **空框（只有标题行）忠实保留。** MkDocs 源里标题后未缩进的段落本就不是
   admonition 的内容——转换后同样放框外，别「顺手」把内容塞进框里（语义保真
   优先于观感）。
3. **既有 Obsidian callout 一并规范化**：`>[!x]` → `> [!x]`；紧跟标题的未加前缀
   正文行（lazy continuation）逐行补 `> `；标题遗留的 `"引号"` 去掉；类型大小写
   对齐标准。
4. **行尾风格保持**（vault 内 CRLF/LF 混用）：读时 `newline=''` + 探测
   `'\r\n' in raw`，写回用同一 eol。
5. **先备份再写**：单文件 `/tmp/<name>.bak` 或同目录 `_bak/`；批量用同目录
   `.callout-backup/`。报告里写明备份位置。

## Script

`scripts/admonition_to_callout.py FILE [FILE ...]` — 单文件/批量原地转换 + 备份 +
自动校验（残留标记非零退出）。核心转换逻辑在 2026-10 会话对
`版本管理与合作.md` 实跑验证：31 个 admonition（含 2 嵌套）+ 2 个既有畸形
callout 全部转换/修正，校验全过。用前按需核对脚本头部的 TYPE 表与标准文档一致。

## Verification gate (逐项跑过才算完成)

脚本内置 + 人工抽查：

- fence 感知地查残留 `!!!`/`???` → 0（fence 内除外；缩进残留会被标记出来人工处理）
- callout 头计数 = 转换数 + 原有数；无 `>[!`（缺空格）
- 嵌套（`^> > \[`）与折叠（`^> \[!\w+\]-`）各 spot-check 一处
- 打印 3–4 个关键区域的上下文行：嵌套块、折叠块、callout 内的 ``` 代码块
  （每行都应有 `> ` 前缀）
- 确认 diff 示例 fence 里的 `+!!!` 原样还在

## Pitfalls

- **行数变少 ≠ 内容丢失**：转换会吃掉 `!!!` 标题与正文之间的分隔空行
  （实例 920→890 行）。用内容抽查验证，别拿行数当完整性指标。
- **`???` 的折叠语义靠类型后的 `-`**；漏掉就变成默认展开，与原文档行为不符。
- **MARKER 正则不带前导空白**：嵌套标记只在「父框正文去缩进后」才被转到；
  出现在列表缩进里、又不在任何框体内的 `!!!` 故意不转（转了会破坏列表结构），
  校验会把它们标为残留 → 人工按列表上下文处理。
- **批量时逐文件验证、逐文件报告**；不要 84 个全改完再验。
- 转换脚本这类一次性文本手术优先放 `scripts/` 复用；别每次重新手搓正则。
