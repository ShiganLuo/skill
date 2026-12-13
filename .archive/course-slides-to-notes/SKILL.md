---
name: course-slides-to-notes
description: "Use when converting course slides into wiki notes."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [notes, obsidian, course, wiki, bioinformatics]
    related_skills: [academic-paper-translation, bioinformatics-wiki]
---

# 课程课件 → Wiki 课程笔记

## When to Use

- 用户给出一门课的课件文件夹（PPT/PDF/docx 混装）并要求「识别内容，将笔记记载到 XX 文件夹」「整理成笔记」「做期末复习资料」。
- 目标是 `BasicKnowledge/<课程名>/` 结构化课程笔记，不是单篇文献翻译（那是 `academic-paper-translation`），也不是 omics 知识页（`bioinformatics-wiki`）。

源：`~/Work/<USER>/Privacy/研究生/课程/<课程名>/`（.ppt/.PPT/.pdf/.docx 课件、期末考试题目.docx、可能还有大纲 docx 和个人汇报 pptx）
目标：`~/Work/<USER>/work/笔记/Wiki/ScienceEngineering/BioScience/BasicKnowledge/<课程名>/`（用户已有 20+ 课程目录，一章一 md 是固定惯例）

## Step 0 — 先读同类笔记定格式

目标目录常为空。读同级 2–3 个课程目录（微生物学、分子生物学是内容丰富的样例）确认骨架：

```yaml
---
title: <第N章 主题>
category: biology/<course-slug>
aliases:
  - <别名>
tags:
  - biology
  - basic-knowledge
---
# <第N章 主题>
```

考试重点文件 tags 加 `exam`。章末「思考题」要保留——那是考试信号。

## 提取流水线（一次跑通）

```bash
pip install python-pptx          # 缺则装；pymupdf / python-docx 同理
soffice --headless --convert-to pptx --outdir <tmp> *.ppt *.PPT   # 老 .ppt 必须先转
```

- python-pptx 逐幻灯片抽 `text_frame.text` + table 单元格；pymupdf 抽 PDF 页文本；python-docx 抽 paragraphs + tables。
- 全部落 `/tmp/<课程>_extract/*.txt`（每章一个 txt，带字数统计确认非空），再**分批 read_file + 分批 write_file**——读一两章写一两章，别把 12 章同时读进上下文，也别一次 12 章塞进单个字符串。

## 写入要点

- 文件名统一 `第N章 主题.md`：课件原文件名常带前缀和日期垃圾（"16-9-第11章--固体发酵--2013-05-23.ppt"），只取 N 和主题。
- 每章保留：核心概念定义、公式（Monod / 阿累尼乌斯 / 对数穿透等，`$...$` 包裹）、数据对照表（温度-时间、K 值、菌种参数）、案例数字、章末思考题。
- 单独写 `期末考试重点.md`：名词解释/简答照抄参考答案原文 + 双链 `[[第N章 主题]]` 回锚 + 各章思考题索引。
- 缺失章节要显式注明（课件包可能缺章，如发酵工程缺动力学/设备/中试放大三章），在第 1 章笔记里写"本课件包缺 X 章"。

## Pitfalls

- **"大纲.docx" 可能其实是某一章的完整讲义**（发酵工程的 1_发酵工程.docx 就是第三章全文展开）——先读内容再决定当大纲还是并入该章笔记。
- **python-pptx 对 .ppt 抛异常 = 没转格式**，不是库坏了；批量 soffice 转换用 600s 超时。
- **课件图片不提取**（凝胶图、响应面图、反应器结构图等），笔记以文字+公式为主；用户点名要图时再单独抽。
- 个人汇报 pptx、附带论文 pdf 不属于课程知识点，不纳入笔记；在交付说明里提一句即可。
