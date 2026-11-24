---
name: thesis-results-writing
description: Use when writing thesis results sections from Omics data.
version: 1.2.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [thesis, writing, docx, omics]
    related_skills: [thesis-format-cn, docx]
---

# Thesis Results Writing (Chinese thesis, Omics-fed)

Compose or revise results sections of the user's thesis
(`/data/16T/luosg/data/毕业论文.docx`) from MEASURED Omics pipeline
outputs. Formatting (fonts, margins, section numbering) is governed by
thesis-format-cn; this skill governs CONTENT: section structure, claim
discipline, grounding, and the docx-insertion conventions that keep the
thesis consistent.

## When to Use

- Writing a results subsection planned in a 写作构思/section-plan .md that
  sits next to the pipeline output dir (e.g.
  `output/<Project>/<Module>/3.2.2.2节写作构思.md`).
- The user asks to 完成 P2 / 写某节 / 补充某段 / 把结果写进论文 referencing
  the thesis.
- Grounding a methods paragraph in what the pipeline actually executed.

## Planning a section (写作构思 authoring)

When the user asks how to write a section or how to bridge into the next
one, author a section-plan .md next to the pipeline output dir
(`output/<Project>/<Module>/<N>节写作构思.md`, Chinese) in the canonical
block order (skeleton: `templates/section-plan-template.md`):

1. 定位与核心命题 — one core proposition + an evidence-layer table across
   sibling subsections; each subsection owns exactly one layer (e.g.
   转录程序 / DNA 序列 / 转录效应) so the chain reads as one argument.
2. 数据与设计盘点 — samples/contrasts + artifact→figure/claim map.
3. 写作主线 — one narrative axis (e.g. control→intermediate→test gradient).
4. 段落结构 P1–Pn — per paragraph: content + the single claim it carries.
5. 决策点 — numbered open decisions, each with a recommended default.
6. 局限 + 与相邻节衔接 + 过渡样稿 (drop-in transition prose) + 待算数据
   索引 (artifact paths for later number-mining).

Bridge design (always-on): each subsection's conclusion must ANSWER the
question the previous subsection posed and POSE the question the next one
answers. A null result is a chain link — write what it establishes about
the main thread, never a "没发现" ending. The canonical pivot from a
quantity-level null result to an effect-level question: 量的稳定 ≠ 效的
稳定 (equal burden says nothing about functional consequence). Before
finalizing a bridge, compute the facts it rests on (site overlaps, group
distributions) in-session and cite the numbers in the plan.

Domain depth for variant×transcript sections (evidence tiers, RNA-call
filtering, existing-caller reuse, effect-type checklist, pVAC-Seq fit):
`references/variant-rna-evidence-grading.md`.

The section-plan .md is the user's personal working paper: iterate IN PLACE
(overwrite the same file when a framework is redesigned), never accumulate
versioned intermediates (_v1/_v2/_v3 siblings) — they get deleted on sight.

Domain depth for mutational-spectrum/signature sections (trust levels per
output layer, flat-signature degeneracy):
`references/mutation-spectrum-interpretation.md`.

## Procedure

1. Read the section-plan .md first: it fixes the paragraph design (P1–Pn),
   which table/figure goes where, and the open decision points.
2. Mine every number from real artifacts BEFORE writing — `qc_summary.tsv`,
   `burden_summary.tsv`, VCF headers, `*.hs_metrics.txt`. Compute any
   [待算] placeholders; never ship an invented or remembered number. Every
   figure in prose must trace to a file read in the same session.
3. Locate the insertion anchor with docx skill reads: `--structure` for the
   heading outline, `--text` to confirm the exact anchor paragraph. Back up
   the docx (e.g. `毕业论文.docx.bak_<step>`) before the first write.
4. Clone conventions from the document itself, never from defaults: body
   paragraph `pPr` from an adjacent body paragraph; caption `pPr` from the
   nearest existing 表 N / 图 N caption; table `tblPr` (Table Grid +
   borders) from an existing table. A source run may carry NO explicit
   `rPr` (formatting is style-inherited) — treat missing `rPr` as "inherit
   from style", never invent defaults. 表题在表上方、图题在图下方；number
   sequentially from the highest N already present.
5. Insert order: anchor on the NEXT heading and `insert_paragraph_before`;
   build the table with `doc.add_table` then `addprevious(table._tbl)` to
   move it into position; expected local order is lead-in text → 表题 →
   table → 表注 → following prose.
6. Verify: `docx_validate.py`, then re-read the modified range and check the
   paragraph-count delta and table order (a paragraph landing before the
   table note instead of after is the common misplacement).

## Pitfalls (user corrections, binding)

- **An overview table exhausts the numbers — do not restate them in
  per-class subsections.** When a summary table already carries every
  count (QC + four variant classes in one table), follow-up subsections
  that repeat the numbers are redundant and get cut. Merge per-class
  treatment into compact paragraphs carrying ONLY the increment:
  statistical judgment (group means, range overlap, n=2 caveat),
  methodological limits (exome SV sensitivity → "negative within the
  detectable range, not an exhaustive exclusion"), and interpretation
  (CNV segment counts driven by segmentation parameters, not discrete
  events). The table owns the numbers; prose owns the judgment.
- **Colloquial register is rejected.** Framings like 以检验这一初步印象
  are not 学术语言. Transition sentences must promise exactly what
  follows — a dangling 将在下文分别阐述 after the promised sections were
  merged away is a defect.
- **Claims must match the evidence class of the metric.** A sex-chromosome
  depth-ratio check proves identical sex-chromosome composition and rules
  out sample swap; it does NOT prove strain identity (that is argued by
  the strain germline-resource design) — and never cite cell-line
  provenance details (e.g. androgenetic origin) you have not verified in
  literature. Write only what the measurement in hand supports.
- **Ground methods statements in execution artifacts, not the current
  workflow source.** To state what the pipeline did, read the VCF's
  embedded `##GATKCommandLine`, the `log/cmd/*.sh` receipts, and compare
  file mtimes — a workflow .smk edited after the run misdescribes it.
  When the user declares a corrected design canonical and dismisses an
  executed-but-superseded run, document the canonical design, not the
  stale receipt.
- **Reconcile count denominators before citing variant counts.** A burden
  summary may carry target-restricted PASS counts while the filtered VCF
  holds 10x more records including non-PASS; a naive VCF record count
  silently contradicts the table in the same section. Filter to PASS (or
  the artifact's own scope) and state the denominator. When the artifact's
  scope and the section's canonical scope DIVERGE (a same-sample
  comparison across the two layers disagrees beyond noise), caveated
  prose on the wrong layer is not the fix: scope the PRODUCING MODULE to
  the canonical set (default-on filter plus an escape-hatch flag),
  regenerate the whole dependent chain, and cross-check the regenerated
  key numbers against an independent recomputation in-session before
  citing them.
- **An analysis belongs in a section only when its OUTPUT evidence layer
  matches the section's claim layer — matching input data is not enough.**
  A neoantigen/MHC-presentation predictor consumes the same VCF+RNA-seq
  as a transcriptional-effects analysis but yields translation/immune
  evidence; slotting it into a transcription section muddles the evidence
  chain. Keep such tools for a safety/immunogenicity appendix at most.
- **When the user rejects a proposed framework as too coarse and names a reference implementation, decode the reference from its source scripts before redesigning.** Read every script in the pointed-to module and reverse-engineer each code's semantics from the branching logic — WHICH input table a code appears in is part of its meaning (a "detected-but-distrusted" marker that exists only in the shared-call table is not a ladder rung). State the decode with source-line references, document every deliberate divergence (clinical pass-sets vs research pass-sets, threshold-operator drift), and end the design doc with an explicit [待定] checklist (item / default / alternative) so the review has a decision surface. A redesign that silently drops a quarantine code the reference defines reintroduces exactly the artifact laundering that code guarded against.
- **An analysis-module design doc that spans two pipelines defines OBJECTS as data objects, not concepts.** When the design glues an upstream pipeline to a sibling one (WES somatic calls × RNA-seq), "对象" means: a system-context diagram of where the new module sits; an input-file table (every artifact with its concrete path pattern, verified on disk); an intermediate/output file table; the record-level join key; and a metric dictionary where EVERY metric is typed by source — [S] read from a software product's column (name the file and column), [B] computed from a BAM at runtime, [D] derived from other metrics. A taxonomy of conceptual classes with no file/column provenance reads as naive and gets rejected; also list the metrics you deliberately do NOT consume (already spent by the upstream filter) so nothing gets double-invented. Close with a to-write / not-to-write implementation checklist so the boundary against both existing pipelines is explicit.
- **Figure sets derive from the claims backwards, not from what the
  pipeline emitted.** Every conclusion carried in prose needs its evidence
  figure (best-match bars, similarity heatmaps) or the claim is cut;
  figures of intermediate quantities (e.g. exposure bars of a degenerate
  refit) evidence no conclusion and do not go in. When the evidence figure
  is missing from the pipeline outputs, the fix is a module change so the
  flow produces it — a figure rendered by hand outside the pipeline
  vanishes on the next rerun and the gap returns. When one figure's
  content is a STRICT SUBSET of another (extracted profiles already shown
  as a column of the match-evidence figure), drop the subset figure end
  to end — rule outputs, outfiles registration, report inventory, and any
  slide embedding it (point the slide at the superset figure) — two
  figures for one claim cost review attention forever.
