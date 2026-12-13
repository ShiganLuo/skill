---
name: writing-style
description: "Use when writing user-facing Chinese prose; anti-AI-voice."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [writing, style, 中文, prose, notes]
    related_skills: [interview-question-bank, wiki-note-editing, developer-tool-documentation]
---

# User-facing prose style (文风)

The user rejects AI-flavored writing and says so bluntly ("纯AI写法，修改一下",
2026-11). Memory-only reminders were not enough — these patterns keep leaking
back into drafts. Run this checklist BEFORE delivering any prose, note, answer,
or report in Chinese.

## 语言：默认中文

用户面向输出默认用中文——报告、问题/修改说明、解释、笔记都用中文交付；只有
用户用英文交流时才跟随英文。

## Rejected patterns (AI腔 — do not ship)

- **自造口诀/框架小标题**: coined mini-frameworks like "三笔账""两个坑""三层
  拆解""破题" as section titles. Instantly reads as AI. Use plain descriptive
  headings ("偏差从哪来" is fine).
- **分层并列**: "第一层…第二层…第三层" or "首先/其次/最后" ladder structure in
  explanations — explicitly criticized as "没逻辑". Replace with causal
  progression: each paragraph's conclusion sets up the next (因为 X → 所以 Y →
  而 Y 引出 Z). Parallel categories are OK only when the content genuinely IS a
  taxonomy (e.g. three independent error sources), and then state the causality
  between them instead of listing them as equal layers.
- **满屏加粗** + **编号排比三连** + rhythmic "不是 X，是 Y" repeated across
  paragraphs (the construction is fine once or twice, not as a beat).
- **Buzzword register**: 赋能、抓手、维度(虚指)、解构. Plain words instead.
- **比喻/故事腔** in explanations — banned for 讲解; a single concrete metaphor
  sparingly is tolerable, a metaphor-driven narrative is not.
- **补充堆文末**: supplementary facts belong woven into the body; only source
  lists / references go at the end.
- **裸列表游离主线**: parallel items (data sources, sensor lists) that don't
  visibly feed the section's through-line sentence, or groups without a one-line
  核心思想 — corrected as "和那句话没对齐…没有总结数据源二的核心思想" (2026-11).
  Fix: promote the through-line out of any single card into a shared summary
  line; give each group its own 核心思想 sentence; make every item visibly feed
  the shared output (e.g. "IoT 做上下文证据，对窗融合进同一个风险分").

## Required voice

- 核心概念先行，因果逐步推导，对照表收尾 (for technical explanations).
- 连贯散文 + 深度. If the content would come out shallow, web_search
  authoritative material (stats, patents, standards) and rebuild with it —
  shallow answers get rejected as AI filler.
- **具体算法 > 管理动作**: when the user asks for 兜底/fallback/"有没有别的办法"
  around a model or method, deliver named implementable algorithms (each with
  mechanism + input→output + which assumption it replaces) — process/management
  measures alone were corrected as missing the point ("兜底我指的是具体的
  算法", 2026-11). Engineering floors (hard thresholds, manual checks) get one
  closing line, not the substance.
- **术语解释给操作化定义**: asked what a term in their analysis docs means
  ("XX 是什么意思"), answer with how it is computed (definition + threshold +
  data source) plus one concrete example from the data (a row, a coordinate, a
  number) and what it can / cannot support — abstract paraphrase of the doc
  text gets "能不能具体一点". The evidence-status tier of the thing being
  explained (候选 vs 已确认) goes in the same answer.
- **模型要落名**: a technical proposal is not done until every trainable piece
  has a named model — a task→model annotation table (首选模型 + 降级/升级路径 +
  输入→输出 + 数据条件/校准). "具体要用什么模型去训练呢，需要在文档标注"
  (2026-11). A menu of algorithm families without a primary pick reads as hedging.
- **指标不拍绝对数**: never commit absolute targets (±30 min, ≥90% hit rate) for
  an environment whose baseline you don't know — "你不知道人家实际产线情况…
  建议模糊一下" (2026-11). Use baseline-relative phrasing ("以现状偏差为基线
  逐月收窄，阈值由使用方按实际节奏标定") and keep a 被追问口径 for "到底多少".
- **分层管线逐层配算例**: when explaining a layered pipeline (事件化→规则层→
  模型层→组合层), every layer gets the same treatment: 一句职责、一个走通的
  数字算例、它的边界、为什么需要下一层. The fix for "我还是不能很好理解" /
  "目前不够详细" is a worked numeric example per layer, not more prose. And
  when the user flags one layer as unclear, expand ALL layers uniformly — the
  complaint moves ("事件化我理解了" → later "事件化…目前不够详细", 2026-11);
  don't wait to be corrected layer by layer.
- **附录单一制**: one document, one "# 附录" with continuous lettered groups
  (A 背景知识 / B 口径锚点 / C 公式推导); two "# 附录" headings were corrected
  ("有两个附录，考虑合并一下", 2026-11). Cross-refs use group anchors
  (见 # 附录 C1), never "文末附录" (content moves).
- 讲解大白话; formulas first + prose around them (for notes with math).
- 面试话术: colloquial, complete enough to say verbatim; 口径一致 = same story
  + proactive disclosure.
- Discussion/open questions: questioning the question's premise is GOOD when
  evidence contradicts it (landed well: challenging "染菌复盘都是人员操作问题"
  with industry stats showing 操作问题 only ~10%). Do it with sourced numbers.

## Mode switching: prose first, structure on request

- Default deliverable = connected prose + complete spoken scripts (面试答案
  每题配完整开口话术 — 只给策略不算交付; keep 追问预案 for anticipated follow-ups).
- On 「拆成结构化点」「做成 PPT 展示汇报」: convert to page-level blocks
  (P1–P5 per question/topic), short factual bullets, one group per page, no
  prose paragraphs; keep the spoken script as 讲稿备注 under each topic; split
  background/appendix topics into their own numbered pages (A1–A4, B1–B3).
  Bullet facts stay verifiable (numbers, patent IDs, quoted stats).

## 讲解稿（照读话术）的口语化规范（2026-11 梅花讲解文稿多轮返工）

PPT 讲解文稿（每页话术照读）的风格基准 = 用户手改的封面/概览页；动笔前先读用户
手改的那几页定调，再照此修其余页。已验证的规范：

- **路标句先行**：每页开头交代“这页在整体结构的哪一步”，兑现概览页承诺的路线图
  （“我将从现状->原因->解决方案->效果四方面展开” → 各页开头“先看现状/接下来是原因/
  下面是解决方案/最后是效果”）；第一人称讲述（“我按…来讲”），逻辑链用 `->` 箭头。
- **单遍过，禁“先列清单再回头逐条讲”**：条目直接“一是 X：机制，后果。二是…”一遍带完。
  预览清单 + 二次展开（“蒸发强度这条，…数据这条，…”式回指）被打回（“p4有点不顺”，
  用户手删了预览枚举）；条与条之间加因果递进（“就算算得准，执行还会偏”）而非平铺。
- **跨页口径呼应**：上一页的根子清单与下一页的原因清单一一对应并显式搭桥（“这三条根子
  落到偏差上，具体出在三个地方”），别让两个近似但不同的“三条”并存。
- **书面腔 → 口语对照**（“P5有些文字过于书面”逐条返工）：被动式“由物料平衡算出来”→
  “用物料平衡算出来”；压缩短语“蒸发强度按指数衰减推到阈值的时刻”→“按指数衰减往下走，
  衰减到阈值的那一刻就是…”；电报腔“档案积累”→“偏差档案一笔笔攒下来”；IT 黑话
  “时间戳回写”→“打时间戳、回填系统”；过省“两条链取先到”→“两条链取先到的那个时刻”。
- **排比拍子去重**：同一结论句一页内出现两次即收敛为一次（与“不是抓人，是防呆”同源教训）。
- **算例的场景数据必须与所讲机制自洽**：给 Platt 拟合编的分箱真实率不随分数单调时，
  真拟合出来的曲线对不上任何一箱（实测踩过，数字“真算”但例子“假”）——先验证场景数据
  满足机制的约束（单调、量纲、边界），再跑计算。

## Worked example (2026-11, 蒸发器/染菌 discussion answers)

- Rejected draft: sections "破题：差异是三笔账" / "两个坑必须提前想好",
  opener "这道题分三层", bold on every second line, "两条腿都要有"-style
  metaphors → user: "纯AI写法".
- Accepted rewrite opener: "计划停车时间现在是人从 DCS 上一段一段调数据、
  加上物料使用情况手算出来的，实际停车又对不上。要解决得先搞清楚差在哪。"
  — no coined frames, cause leads to cause. Full before/after notes:
  references/2026-11-ai-voice-rewrite.md.
- Rejected fallback answer (2026-11): "滚动重算 + 排产留缓冲 + 培训" process
  measures → user: "兜底我指的是具体的算法". Accepted: GP 回归 / Split
  Conformal / Kalman / CUSUM-BOCPD / Hedge 专家加权 / LightGBM 分位数 / kNN,
  each mapped to the assumption it covers (形状/区间/噪声/事件/分歧/精度/冷启动).

## Related deliverable skills

- Interview question banks / strategy docs / discussion-question solutions:
  `interview-question-bank` (its own format rules + 应对策略文档 section apply
  on top of this voice).
- Obsidian vault notes: `wiki-note-editing`, `obsidian-markdown-safety`.
