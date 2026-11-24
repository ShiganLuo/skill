---
name: vault-overview-index
description: Use when asked for a folder 总览/MOC index in the vault.
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [obsidian, notes, moc, index, overview, wiki]
---

# Vault Folder Overview (总览) Index

## When to Use

Generate ONE index document that maps every note in a vault folder to its
place in a knowledge structure — user asks "给 X 目录做一个总览" /
"总览文档" / "MOC". Deliverable is a single new or filled `.md`, nothing else
in the tree changes.

Not this skill:
- moving/deduping/splitting folders → `vault-structure-reorganization`
  (it carries an older MOC-in-passing note; generation of the overview doc
  itself lives here)
- editing an existing note's content/frontmatter → `wiki-note-editing`

> Overlap note for the curator: `vault-structure-reorganization` step 7 and
> its MOC mentions partially cover index generation, but that skill is
> user-owned (adoption pending) — this skill owns the generation workflow.

## The approved paradigm (match the existing family)

The user has commissioned this four times in a row — Math → Python → R →
Develop, each opened with "同样给…做一个总览" — always meaning *same style as
the last one*. Before writing, READ one existing index from the family and
mirror it; the reference is:

- `ScienceEngineering/DataScience/MachineLearning/MachineLearning.md` — the
  original paradigm (编号分类 + 表格 + 类型标签 + 学习路径)
- siblings: `ScienceEngineering/Math/Math.md`, `DataScience/Python/Python总览.md`,
  `DataScience/R/R.md`, `Develop/Develop.md`

Skeleton (also in `templates/overview-index.md`):

1. frontmatter `title` + `type: index` (+ `related::` if the family uses it)
2. blockquote intro: folder as a **knowledge stack**, not a topic list
   ("这不是语法手册，而是…工具栈"), note count, cross-links to sibling indexes
3. numbered sections 一、二、… ordered by knowledge progression
   (基础 → 工程 → 应用 → 面试/进阶), each a
   `| 笔记 | 类型 | 摘要 |` table; type tags: 教程/基础/原理/工程/应用/报错/
   方法论/速查/外部克隆/题解/占位
4. **重复文件与占位（整理提示）** — record byte-identical pairs, forked
   copies, frontmatter-only stubs, overlapping topics. RECORD ONLY; user
   decides去留. Never delete as part of making an overview.
5. **学习路径建议** — ASCII flow diagram through the sections
6. keep any pre-existing auto block (`folder-index-content`) verbatim at the
   end; keep existing 参考资料 sections

## Playbook

1. **Recon (one script, read-only).** Walk the folder skipping
   `*_Attachments`: count `.md`, map dir tree, extract frontmatter
   `type: index` hubs, sample each note's headings + first prose paragraph
   (strip code fences first — `# comment` lines inside python blocks pollute
   heading lists). Detect:
   - **hubs**: `type: index` + tiny size → candidates to fill in place
   - **external clones**: README present, `content/chapterN` or
     `chapter_xxx/` layouts, book-style numbering, huge uniform counts.
     mkdocs-material imports betray themselves by **content markers**:
     `{#anchor}` heading suffixes, `icon: material/...` frontmatter —
     use these when the `source: 转载` flag is missing (2026-11 Linux
     总览: 59 flagged 转载, an entire second mkdocs batch unflagged —
     flags lie, content markers don't; report the口径不一 as 整理线索)
   - **duplicates**: `filecmp.cmp(a, b, shallow=False)` for candidate pairs
     (same name anywhere, or same size); also count same-name/diff-content
     forks (both sides have unique files → needs human decision).
     filecmp only catches byte-identical pairs — **ALSO run
     `difflib.SequenceMatcher` on same-basename or same-size±2% pairs**
     and record ratio ≥0.95 as 近重复 (2026-11 Linux 总览: `容器.md` vs
     `Linux容器.md` = 99.45% similar, different names AND sizes —
     invisible to both filecmp and the same-size heuristic). But that
     still misses two shapes — cover both:
     **包含式重复** (2026-11 Windows 总览: `wsl.md` 283B was a verbatim
     subset of `wsl2.md` 740B — different names, sizes 2.6× apart,
     invisible to every pair heuristic; only first-paragraph sampling
     exposed it): compare the first prose paragraph of every note and
     flag identical openings as suspected containment. **聚合副本**
     (2026-11 BasicKnowledge 总览: `普通生物学/` fanned out 5 near-copies
     of other courses' notes at 0.79–0.999 ratio — `动物.md`≈
     `动物学资料整理.md` 99.9%, `植物.md` 92%, `生理.md` 83%…): when a
     "hub" dir holds big notes whose openings match notes elsewhere, run
     a targeted cross-dir difflib at a LOWER threshold (≥0.75, compare
     content prefixes + a length-ratio filter to keep it fast) and record
     the hits as 近重复(聚合副本) — at 0.79–0.95 they are the same
     knowledge forked, not coincidental similarity.
   - **whole-folder forks**: `find` vault-wide for sibling dirs with the
     same name, filecmp the pairs — 2026-11 Experiment 总览: the folder
     was a byte-level copy of `BioScience/Experiment/` (11 identical
     pairs, 1 with image-path-only diff), 6 files stranded in the source
     folder. When a fork exists, **every table link must be vault-full
     path-qualified** (10/11 basenames collided vault-wide; bare links
     resolve to the wrong folder), and the fork + stranded-file list goes
     in 整理提示 with links — merge direction is the user's call.
2. **Target file decision.** Eponymous file is an `type: index` stub →
   fill it (R.md 178B, Develop.md 64B). Eponymous file is real content
   (Python.md = 579KB tutorial) → new `<Dir>总览.md`, and say why in the
   intro so the user isn't confused about which file is the entry.
3. **Scale adaptation.**
   - ≤30 notes → one table row per note, per-note摘要.
   - hundreds+, or heavy vendored content → ASCII 全景图 at the top with
     per-branch counts and性质 tags; external libraries get ONE entry each
     with size + "不逐篇索引"; only 自写 notes earn rows. State the
     split in the intro (e.g. 约 790 外部 / 310 自写) so the flatness is
     explained, not accidental.
   - **course-collection shape** (2026-11 BasicKnowledge 总览: 248 notes
     in 28 course dirs): rows still earn one per note, but group them
     under numbered knowledge clusters (分子→细胞→个体→群体→工具→综合)
     with `#### <课程>(N 篇)` subsections per course dir. Course dirs
     have a predictable anatomy (own MOC stub / 章节笔记 / 期末考试重点 /
     真题) — type-tag the exam-prep notes 题解 so the 期末冲刺 route is
     greppable. Cross-course name collisions (绪论×6, 期末考试重点×4)
     make bare links ambiguous: use `[[课程夹/文件名|短名]]` everywhere
     and note the collision scheme in 整理线索.
   - **sub-index router shape** (2026-11 BioScience 总览: 431 notes where
     BasicKnowledge/ (248) and Bioinformatics/ (177) each already carry a
     mature sub-index): the parent is a ROUTER — one entry per branch
     pointing at its sub-index + a branch-composition table
     (`| 子夹 | 篇数 | 内容 |`), per-note rows only for the small leftover
     clusters (5-note 医药专题). Do NOT re-index subtrees the sub-indexes
     already own; the verifier's UNREF will list ~400 subtree notes —
     expected at router level. State the split in the intro (N 篇归子索引
     / M 篇本页逐篇) so the flatness is explained, and record cross-index
     count mismatches (sub-index claims 179 vs scan 177) as 整理线索.
     Also run the verifier on EACH sub-index and record its findings in
     整理提示 (2026-11 DataScience: the "逐篇索引" claim was false —
     ML hub had 40 UNREF = 36 book chapters summarized by design + 2
     genuine gaps + 2 dup variants; Python/R hubs each carried 1 dead
     annotation link to a deleted duplicate). A router that delegates
     coverage to children inherits their gaps — verify the children or
     the intro claim is unverified.
4. **Write, then verify with the script** (see below). Fix and re-run until
   0 broken.
5. **Report**: file path, link/note counts verified, claimed total vs
   script total reconciled, and the 整理线索 found (duplicates/placeholders)
   as an explicit list — those are findings the user wants even though you
   didn't act on them.

## Follow-up：用户采纳整理线索、下令合并/删除时（2026-11 Experiment 双目录实测）

整理提示记录的 fork/重复被用户采纳并下令（"迁移合并吧，旧夹可以删除了"）时，工作不止
重写索引，按序收口：

1. **先重扫两边目录，旧快照全部作废**：用户常在索引交付后自己动手重组——本案把平铺
   文件按索引板块挪进 6 个子夹、还自己把索引链接改成 vault-full 路径。目标夹的结构就是
   用户的结构，孤件按它落位；我方旧分类方案不再作数。
2. 逐对比对源/目标（filecmp + difflib）：逐字节相同 → 目标为准，源侧直接弃；有差异 →
   用户改过的一边赢（看内容+mtime），差异仅图片路径时把 `_Attachments/` 一起迁。
3. 孤件迁入对应子夹，`_Attachments` 随笔记走（mv 保留 mtime）；迁后修笔记内图片引用
   （全路径 wikilink 要带上新子夹层级），**逐张验证图片文件真实存在**。
4. 删源夹前 **全库 grep 源夹路径** 找反向引用（排除源夹自身），逐条修完才删；删除经
   用户授权后执行并验证目录消失。
5. 索引收口：迁入件补行（覆盖回 100%）、整理提示第 1 条改写为「合并记录(日期)：做了什么」、
   指向已删路径的链接全部重定向到新位置、intro 篇数重算，重跑 verifier——0 broken、
   unreferenced 只剩设计内的（vendored 归总）。交付报告列迁移清单+放置理由（新子夹是
   我方判断时要明说"不合意说一声我挪"）。

## Verification gate

`scripts/verify_overview_index.py <index.md>` resolves links the way Obsidian
does — three levels, in order:
1. relative to the index file's own directory (short local paths)
2. relative to each ancestor of the index dir (vault-full paths like
   `Wiki/ScienceEngineering/.../Tools` that Obsidian auto-rewrite writes)
3. basename search across the vault (root = nearest ancestor containing
   `.obsidian`) — bare `[[anndata]]` shortest-path links live here

Also: strips code fences (shell `[[ ]]`), splits alias on the first
**unescaped** pipe (handles `[[t\|alias]]` in tables), drops `#anchors`.
**Fenced blocks only — inline code is NOT stripped**: a `` `[[绪论]]` ``
written as a prose *example* of an ambiguous link is still parsed as a
real link and surfaces as AMBIG noise (2026-11 BasicKnowledge: had to
rewrite the example twice). Write illustrative link syntax in plain
quotes ("绪论" 这类短链接), never as bracket syntax, even in backticks.

Output classes:
- **BROKEN** (exit 1) — no resolution at any level
- **AMBIG** — basename matches >1 file; Obsidian picks one, review by hand
- **UNREF** — note under the folder not referenced by any link; a review
  list, not a defect list (hubs, duplicate-group members, vendored trees
  summarized in prose all land here legitimately)

A resolver that only does level 1 produced 21 false "broken" links on real
deliverables (shortest-path + vault-full forms) — all three levels are
required, not an optimization.

Reconcile the **claimed count in the intro** against the script's note
count — a wrong number in the first line undermines the doc. The same
reconciliation applies to **every hand-written count**: parenthesized
per-branch totals in the ASCII 全景图 and "空占位 N 篇" claims next to
enumerated lists (2026-11 BasicKnowledge: hand-summed 28 dir counts and
wrote 52 as 42, and labeled an 8-item stub list "6 篇" — both caught only
because the numbers were re-added from the recon output). Generate all
counts in the recon script and paste them; never hand-add.

## Pitfalls

- **The vault is live; an index goes stale.** Files a deliverable links to
  get deleted/renamed by the user between sessions — especially files the
  index itself flagged in 整理线索: after I reported `可视化/temp.md` and
  `生信分析/生信分析.md` as byte-identical duplicates, the user deleted them
  (and restructured `生信分析/`) before the next session, leaving 2 broken
  links. On any follow-up touching the same folder, re-run the verifier
  FIRST; a BROKEN link to a file you once flagged as a duplicate usually
  means *the user acted on your advice* — update the index row (drop or
  retarget it), don't "restore" the deleted file.
- **Relative link depth from a deep index.** From `DataScience/R/R.md`,
  the Math index is `../../Math/Math`, NOT `../Math/Math`. I made this
  error twice in one session. Never eyeball `..` segments — let the
  verifier resolve them.
- **Alias vs target in table links.** Markdown tables force
  `[[target\|alias]]`; a naive regex split on `|` treats the alias as the
  path and reports false broken links (or "fixes" a working link into a
  broken one). Split on unescaped pipe only.
- **Obsidian rewrites links under you.** Auto-converts short links to
  vault-full paths or bare basenames and can leak a path fragment into a
  link (`[[Wiki/.../报错]]`). The file may change on disk between your
  write and your patch — the patch tool's "modified since last read"
  warning is the signal to re-read before editing. Never hand-normalize
  link forms the verifier already resolves.
- **Don't flatten a family.** A new overview must look like its siblings
  (same heading numbering, same table columns, same closing sections);
  users commission these with "同样" and compare them side by side.
- **Frontmatter lies; content markers don't.** `type: index` on a 579KB
  tutorial (Python.md), `source: 转载` missing on obvious mkdocs imports —
  classify vendored/stub/hub content by body signatures (mkdocs `{#anchor}`
  /`icon:`, chapter numbering, size), never by flags alone. The intro's
  自写/转载 split feeds the claimed count, so a flag-based count is wrong
  by construction; where flags and content disagree, say so in 整理线索.
