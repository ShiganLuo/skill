---
name: thesis-format-cn
version: 1.0.0
author: luosg
description: "Apply the user's Chinese thesis Word format to thesis docs."
metadata:
  hermes:
    tags: [word, docx, thesis, format]
    category: productivity
    related_skills: [docx]
---

## When to Use

当用户要求生成或改排毕业论文格式的 Word 文档,或提到"论文格式/毕业论文排版/页码分节"时加载本技能;格式细节以正文规范为准,不要用其他高校模板替换。

# 中国高校毕业论文 Word 格式规范

用户指定的权威格式(2026-10 确认)。所有字号、边距以本规范为准,不要自行替换为其他高校模板。

## 字号对照(pt)

初号42 小初36 一号26 小一24 二号22 小二18 三号16 小三15 四号14 小四12 五号10.5 小五9

## 一、页面设置

- 边距:上 2.54cm、下 2.54cm、左 3.67cm(装订边)、右 2.67cm
- 页眉距边界 1.5cm,页脚距边界 1.75cm
- 行间距:全文 **1.35 倍**(python-docx:paragraph_format.line_spacing = 1.35)

## 二、目录

- "目录"二字:小三号(15pt)宋体加粗
- 目录内容:小四号(12pt)宋体,页码数字右对齐(TOC 域自带制表位;自制目录用右对齐制表位加点线前导符)

## 三、页眉与页码(核心难点:分节)

- 页眉、页码**从中文摘要开始出现**(封面无页眉页码)
- 页眉内容 = 该部分标题(如「摘要」「Abstract」「目录」、各章标题)
- 页码分段:摘要/Abstract/目录 = 罗马数字 I,II,III…;正文第一章起 = 阿拉伯数字 1,2,3…
- 实现要点:摘要前插入分节符(新节)。每节 sectPr 里设 w:pgNumType(罗马节 fmt="upperRoman" start="1",正文节 fmt="decimal" start="1");正文首节页眉需断开「链接到前一节」(header.is_linked_to_previous = False);页眉距离 section.header_distance = Cm(1.5)、footer_distance = Cm(1.75)
- 页码域:PAGE 字段;页脚中英文混排时保留各自字体

## 四、摘要

1. 中文摘要:论文标题小二号(18pt)宋体加粗;「专业、学号、姓名、指导教师」行五号(10.5pt)宋体;「摘要」两字**四号(14pt)宋体**;摘要内容小四号(12pt)宋体;「关键词」三字小四号宋体**加粗**(关键词内容不加粗)
2. 英文摘要:论文标题小二号 Times New Roman 加粗;「Abstract」四号 TNR;内容小四号 TNR;「Keywords」小四号 TNR 加粗

## 五、正文

- 章节标题:**四号(14pt)宋体**(默认加粗)
- 正文内容:小四号(12pt)宋体,西文 Times New Roman;首行缩进 2 字符(w:ind w:firstLineChars="200",不要用固定 Pt)

## 六、图表

- 图表内容(含表格内文字、图注):五号(10.5pt)宋体
- 表题在表上方、图题在图下方,按出现顺序编号(表1/图1)

## 七、参考文献

- 「参考文献」标题:四号(14pt)宋体
- 条目内容:小四号(12pt)宋体;英文条目小四号 Times New Roman

## 八、致谢

- 「致谢」两字:四号(14pt)宋体;内容小四号(12pt)宋体

## python-docx 落地要点

- 中文字体必须设 rFonts/w:eastAsia,只改 font.name 不够:rpr.find(qn('w:rFonts')).set(qn('w:eastAsia'), '宋体')(样式级在 style.element.get_or_add_rPr())
- 表格黑边框:删旧 w:tblBorders,重写六边(top/left/bottom/right/insideH/insideV)single sz=4 color=000000
- 表内文字五号:逐 cell 段落 run 设 Pt(10.5),同时重设 eastAsia
- TOC 用域 TOC \o "1-3" \h \z \u,打开文档后 F9 更新
- 字体:标题一律宋体(本规范无黑体要求);封面如学校另有规定以学校为准

## 检查清单

生成后逐项核对:边距/行距 1.35;封面无页码;摘要起页眉+罗马页码;正文起阿拉伯页码重新从 1;各级字号;表题上/图题下;参考文献中英文字体区分。