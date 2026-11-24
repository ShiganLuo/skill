---
name: literature-note-intake
description: "Use when adding new 文献笔记: link related:: + update 术语 docs."
version: 1.0.0
author: luosg
license: MIT
metadata:
  hermes:
    tags: [obsidian, wiki, note-taking, literature]
    related_skills: [wiki-note-editing, obsidian-markdown-safety]
---

# 新文献入库:related:: 双链与术语文档更新

## When to Use

- 新的 `@citekey` 文献笔记进入 `Wiki/文献阅读笔记/文献/`(Zotero 导入/手工创建)后,用户说"入库/挂链/补 related/更新术语表"
- 批量导入后需要把每篇文献关联到 `Wiki/对象/学术名词/` 的术语并更新各术语「各文献主要结果一览」表
- 不适用于:术语文档本身的综述写作(走 wiki-note-editing);文献批量补链的归属审计(走 wiki-note-editing 的术语表参考)

新文献笔记(`@citekey` 形式)进入 `~/Work/luosg/work/笔记/Wiki/文献阅读笔记/文献/` 时,按下述流程补双链并更新关联术语文档。**双链的定义**:文献笔记 `related::` 里的术语链接驱动术语文档末尾 dataviewjs「相关文献」表自动收录该文献——文献侧一跳即达双向效果;**术语文档的 `releated::`/`related::` 字段不加文献链接**(2026-11-21 用户纠偏后的硬约定)。

## 流程

1. **判定归属术语**:读新笔记的 title + 摘要(空占位笔记先取摘要,见 pitfalls 第 3 条),对照 `Wiki/对象/学术名词/` 下的术语文档逐篇人工判定主题归属。标题提到 ≠ 讲这个主题,宽泛词(cancer/突变/小鼠)不挂。注意子串/同音陷阱:MEI 撞 "Meiotic"、LTR 撞 "non-LTR"、POI 撞 "point/poisoning/Poisson"、dataview 的 `includes()` 是子串匹配(`[[SVA_D]]` 会被 `SV` 的表误收,报告即可不修脚本)。

2. **文献笔记写 `related::`**:定位 frontmatter(`---\n...\n---`)结束后、正文前,追加或创建一行:
   ```
   related:: [[Wiki/对象/学术名词/X|X]] [[Wiki/对象/学术名词/Y|Y]]
   ```
   - 一行多链空格分隔,链接写全路径 + 短别名
   - 已有 `related::` 行则**追加在现有链接之后**,不重排不改写既有链接
   - 行名固定 `related::`(文献侧);术语文档侧的历史拼写 `releated::` 是库内既定,**任何编辑都不许"顺手修正"**
   - 笔记若连 `related::` 行都没有,在 frontmatter 后新建该行

3. **更新术语文档**:
   - 「相关文献」dataview 表**不用手动改**(dataviewjs 自动收)
   - 若术语文档有「各文献主要结果一览」表,按既有格式追加一行:
     `| [[@citekey\|短名(作者 年)]] | 年份 | 主题(≤8 字) | 关键结果(含具体数字) |`
     表格内 wikilink 别名竖线**必须转义** `\|`;新行按表格现有排序(通常作者字母序)插入
   - 若综述正文有对应主题小节,补一句把该文献的结果并入(数字优先);文风连贯叙述,不加"补充/新增"之类的戏
   - 术语文档尚无综述(长尾小术语)时,只做第 2 步即可,并在交付报告里提示"该术语无综述,未更新表"

4. **校验(交付前必做)**:
   ```python
   t = t.replace("![[[","![[").replace("[[[@","[[@").replace("[[[","[[").replace("]]]","]]")
   assert t.count("[[[")==0 and t.count("[[")==t.count("]]")  # 注意:正文含 [[N](url)] 式引用时此断言会误报,逐个目检
   ```
   ```bash
   python3 ~/.hermes/skills/note-taking/wiki-note-editing/scripts/verify_note.py "Wiki/..." --vault ~/Work/luosg/work/笔记
   ```
   两步都过才算完。

## 看门狗触发语义(lit_intake_watch.py v2,2026-11-22)

监控脚本输出两类工作行(TAB 分隔,确定性):`intake\t<文件>`(无术语链接,走上述完整流程)与
`table\t<文件>\t<术语>`(术语链接已存在但术语文档结果一览表缺该文献行,**只补表行不动 related**;
含用户手动往已有文献追加链接的场景——链接一加就触发补表)。结清判定=表内已有该文献行或
该术语本无结果表;补行成功前每轮重报。状态文件 `~/.hermes/scripts/lit_intake_state.json`:
首次运行只做基线快照(遗留缺口豁免不追账),之后新增链接才入账。无法判定归属的文件名进
同目录 `.intake_skip`(一行一个)即永久静默。

## pitfalls

1. **wikilink 多括号是高频手误**:一次会话连犯 4 次 `[[[[@x|y]]]`。写完必须跑第 4 步的 replace + 配平断言,别靠目检。
2. **patch 表格行的竖线数**必须与 old_string 完全一致;new_string 里 wikilink 用 `[[路径\|别名]]`(裸 `|` 拆列)。
3. **空占位笔记**(26 行左右、无摘要)先取原文再判定归属与写结果:优先 Zotero 本地 PDF(`zotero://select/items/@key` → `~/Work/luosg/Zotero/storage/<附件key>/文件名`,zotero.sqlite 的 itemAttachments 表映射,`pdftotext` 抽),别烧 web 搜索限额;取不到写"未界定/仅据标题"如实标注。
4. **已撤稿文献**(标题含 RETRACTED 或库内 comment 注明)照常挂链,但表内标注"已撤稿,不作口径来源"。
5. **多术语归属**逐个加链接即可,同一术语不重复;不确定归属宁缺勿滥(挂错比不挂更误导)。
6. **并发防护**:动共享术语文档前看 mtime/ps,别覆盖并行会话的编辑;patch 的 "modified externally" 警告先核实再继续。

## 反例(真踩过)

- 把 `[[SVA_D]]` 归给 SV(子串误判)→ 实为 SVA_D 术语,SV 表由 dataview 误收,不改归属
- 术语文档 related 里堆 113 条文献链接 → 用户纠偏撤销;方向永远是文献→术语
- 空占位笔记直接凭标题写结果数字 → 数字不可溯源,必须回原文/Zotero PDF
