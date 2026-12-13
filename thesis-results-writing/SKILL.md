---
name: thesis-results-writing
description: Use when writing thesis results sections from Omics data.
version: 1.3.0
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
one, author a section-plan .md co-located with its sibling section-plans
for the same results chain — one plan home even when each section's data
lives under a different module dir
(`output/<Project>/<Module>/<N>节写作构思.md`, or the run-tree home
`results/<run>/<Module>/<N>节写作构思.md` when the analysis lives in a
run results tree, Chinese). A cross-system synthesis section (e.g. a
cross-dataset index chapter spanning several run trees plus external
cohorts) has no run tree of its own — its plan lands in the chain's
existing plan home beside the sibling plan, never in a newly invented
tree. Author in the canonical
block order (skeleton: `templates/section-plan-template.md`):

1. 定位与核心命题 — one core proposition + an evidence-layer table across
   sibling subsections; each subsection owns exactly one layer (e.g.
   转录程序 / DNA 序列 / 转录效应) so the chain reads as one argument.
2. 数据与设计盘点 — samples/contrasts + artifact→figure/claim map.
   When the section consumes data not yet in hand (external cohorts), or
   the user stresses 数据资源调研, the inventory is itself a deliverable:
   a data-acquisition route table (resource, URL verified in-session, open
   vs controlled access, which claim each feeds) mined before drafting
   paragraph structure — a plan promise backed by unobtainable data is the
   unanswerable-promise defect in planning form.
3. 写作主线 — one narrative axis (e.g. control→intermediate→test gradient).
4. 段落结构 P1–Pn — per paragraph: content + the single claim it carries.
5. 决策点 — numbered open decisions, each with a recommended default.
6. 局限 + 与相邻节衔接 + 过渡样稿 (drop-in transition prose) + 待算数据
   索引 (artifact paths for later number-mining).

Pre-authoring audit (always-on): the draft's numbers come from the output
tree it was written from, and a rerun replaces that tree. Before drafting
the plan, diff the live draft's numbers and figures against the CURRENT
artifacts and record a conflict table (draft claim → current artifact
value → verdict: usable / scope-divergent / artifact-missing) inside
数据与设计盘点 — when a number's artifact is missing or a recount
disagrees, trace and verify its source chain per
`claim-provenance-tracing` before settling the verdict; certify
each surviving number with its count layer
(full VCF records / PASS / PASS+targets) and source file — one section
can legitimately quote three layers of the same callset, and only the
labeled layer is citable. Where a number's layer diverges from the
section's canonical scope, the fix is the producing-module rescope of
the count-denominator rule below, carried as a numbered decision point
so the user settles the regeneration before prose mining.

Bridge design (always-on): each subsection's conclusion must ANSWER the
question the previous subsection posed and POSE the question the next one
answers. A null result is a chain link — write what it establishes about
the main thread, never a "没发现" ending. The canonical pivot from a
quantity-level null result to an effect-level question: 量的稳定 ≠ 效的
稳定 (equal burden says nothing about functional consequence). Before
finalizing a bridge, compute the facts it rests on (site overlaps, group
distributions) in-session and cite the numbers in the plan. The
authoritative bridge is the previous subsection's closing text as
currently written in the thesis, not its plan draft — plans go stale
once the prose lands; quote the live text in the plan. Then check the
inherited promise is deliverable: it must match the section's evidence
layer AND the data actually in hand (search for matched data elsewhere
before concluding none exists). A promise the section cannot fulfill is
a defect — carry the rewrite as a numbered decision point with drop-in
replacement prose.

### Repairing an already-drafted joint (承上启下 audit)

When the user flags a transition as broken, audit the LIVE joint (previous
section's closing paragraph ↔ next section's opening paragraph), not the
plan's sample. First re-derive the current sibling chain from the docx
heading outline: a plan written before a sibling section was added still
ends the chain at its own section and misassigns the chain-closing role.
An outline entry with an empty body is a skeleton, not a written sibling —
anchor joints on the last NON-EMPTY prose paragraph, and list bare
headings (a discussion never written) as open ends of the chain the plan
must state, not joints it can quote.
Then check four failure patterns:

1. Premature closer: the chain's closing phrase (e.g. 承压而不破) is owned
   by exactly one section — the chain's closing section or the discussion.
   An intermediate section that spends it closes the chain early and
   leaves the true closing section nothing to say; intermediate sections
   close only their own evidence layer.
2. Duplicated pivot: the previous section's closing question restated
   almost verbatim as the next section's opening is a stutter, not a
   bridge — the closing sentence leaves the question, the opening states
   the new move (typically the discriminating question only the pair of
   sections creates). When one transition sample spans a joint, assign
   every sentence to exactly one side; the pivot landing on both sides is
   the usual cause.
3. Unanswerable promise: the closing sentence may only promise what the
   next section's data can measure (deliverability rule above); re-word
   the promise to the observable in hand rather than deleting the handoff.
4. Overclaimed negative: never report a feature as absent when the data
   structurally cannot observe it (exome cannot see TE insertions) — that
   preempts the section built to test it and contradicts its rationale;
   route the question forward instead of answering it.

Repair lands as joint-by-joint 原句 / 问题 / 改句 diagnosis plus numbered
decision points with recommended defaults in the section-plan .md (back
the plan file up first), with drop-in replacement prose per joint. The
live docx joints get edited only after the user settles the decision
points — structural changes to the thesis get a proposal first.

Domain depth for variant×transcript sections (evidence tiers, RNA-call
filtering, existing-caller reuse, effect-type checklist, pVAC-Seq fit):
`references/variant-rna-evidence-grading.md`.

The section-plan .md is the user's personal working paper: iterate IN PLACE
(overwrite the same file when a framework is redesigned), never accumulate
versioned intermediates (_v1/_v2/_v3 siblings) — they get deleted on sight.

Domain depth for mutational-spectrum/signature sections (trust levels per
output layer, flat-signature degeneracy):
`references/mutation-spectrum-interpretation.md`.

## Enrichment / rescue conclusion sentences (standing style)

Reversible-intervention conclusions (e.g. ovariectomy → ovarian
transplantation gene-set shifts) follow one template: 干预 → 效应 →
可逆性 → 边界句, one flowing sentence pair per entry
("卵巢切除诱导 I 型干扰素应答相关基因的表达显著上调，卵巢移植后其
表达显著回落，呈可逆性变化。上游触发因素有待研究。")。Numeric
clutter stays out of the conclusion sentences — statistics live in the
adjacent stat table, figure annotations, and the shipped stat TSVs.

Collocation discipline (binding):
- Functional/process-named gene sets (细胞外基质组织, 炎症应答) take
  "相关基因的表达" as subject with 回升/回落; never "特征…回升" —
  a signature does not 回升.
- Response/target-named sets (干扰素应答特征, 靶基因表达) take 上调/
  回落. Enrichment evidence never supports "程序激活 / 功能恢复";
  function restoration is a 边界句 ("有待蛋白及组织学验证").
- Evidence-tier the claims: Ⅰ (ORA+GSEA both ends significant) may say
  "诱导/逆转"; Ⅱ (ORA both ends + GSEA one end) adds "（GSEA 单侧显著）"
  or similar; Ⅲ (ORA only) cites ORA alone and drops GSEA wording.
  Every conclusions block opens with the shared evidence-boundary
  paragraph: transcript-level only, n=1 per group (pseudoreplicates) →
  nominal significance, mechanism statements are 提示/有待研究 only.

## Procedure

1. Read the section-plan .md first: it fixes the paragraph design (P1–Pn),
   which table/figure goes where, and the open decision points.
2. Mine every number from real artifacts BEFORE writing — `qc_summary.tsv`,
   `burden_summary.tsv`, VCF headers, `*.hs_metrics.txt`. Compute any
   [待算] placeholders; never ship an invented or remembered number. Every
   figure in prose must trace to a file read in the same session.
3. Locate the insertion anchor with docx skill reads: `--structure` for the
   heading outline, `--text` to confirm the exact anchor paragraph. Back up
   the docx (e.g. `毕业论文.docx.bak_<step>`) before the first write. When
   asked why a figure/table is missing from the thesis, diff the newest
   `bak_*` backup against the current file first (paragraph-text difflib +
   inline-image count per range) to establish exactly what the previous
   write inserted and what it skipped — diagnose before redesigning.
   The user may replace 毕业论文.docx with a newer self-edited draft
   between sessions: diff it against the newest `bak_*` first and
   re-verify the whole figure/section reference graph before any new edit
   (hand edits renumber captions but rarely the in-text refs). Section
   titles repeat verbatim in the 论文结构/overview paragraphs, so locate
   heading anchors by exact paragraph-text equality within an index
   range (a bare substring search returns 2+ hits), and hold the
   paragraph ELEMENTS as surgery anchors — paragraph indices shift with
   every insert/delete.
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

- **Aggregate statistics in table cells are labeled at first sight or
  they get misread.** Unexplained "mean (range)" cells read as confidence
  intervals and get rejected — with n=2 biological replicates there is no
  CI to show. Match the document's own table convention: when a sibling
  section's tables carry per-sample rows plus a 注 paragraph, rebuild the
  table that way instead of inventing an aggregate-style one. Every
  results table ships a 注 stating what each quantity counts —
  denominator, detectable-range limits, threshold applicability — the
  same way the neighboring tables do.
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
- **A claim naming a genomic category (repeats, heterochromatin) must be
  scoped to what the measured regions actually cover.** Fixed positional
  windows are not annotation intervals: before letting a category claim
  stand ("重复区可及性下降"), quantify the category's annotation coverage
  in those regions (merged-interval overlap + family composition), state
  the measurement subset (sequencing signals average over the
  MAPQ-passing minority inside repeats), and scope the prose to the
  surviving claim (卫星重复富集区(可比对部分)) instead of the broad
  category name. An unqualified category claim draws "能代表吗" — answer
  it with the coverage table, not with an assertion.
- **Experimental-condition details (media, reagent concentrations,
  culture states) come from real sources, never from the plan draft.**
  The data deposit's per-sample protocol fields (GEO
  `acc.cgi?acc=GSE…&targ=gsm&form=text&view=full` →
  `!Sample_treatment_protocol_ch1`) state the conditions exactly as used
  in the cited dataset and pre-empt scraping the publisher's methods
     section (publisher full text is bot-walled on the HTML surface; when it
     is genuinely needed, the publisher-PDF route in blocked-page-recovery
     retrieves it). Original-method
  papers back each formulation's provenance and are cited in the table's
  注 (author-year when the bibliography is Zotero-managed elsewhere).
  Verify any formulation claim in a plan's parenthetical against these
  sources before it lands in prose — a wrong "differs only by X" claim
  propagates into design paragraphs and discussion.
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
  the artifact's own scope) and state the denominator. First DECODE each
  layer's actual filter chain from the producing engine (record scope,
  VAF floor, consequence whitelist, contig universe): two layers counting
  genuinely different quantities of one callset (e.g. a
  protein-impacting-whitelist burden vs all high-confidence SNVs) are not
  divergence — cite both with explicitly labeled denominators. Rescope
  the producing module only when the SAME quantity drifted. When the
  artifact's scope and the section's canonical scope DIVERGE (a same-sample
  comparison across the two layers disagrees beyond noise), caveated
  prose on the wrong layer is not the fix: scope the PRODUCING MODULE to
  the canonical set (default-on filter plus an escape-hatch flag),
  regenerate the whole dependent chain, and cross-check the regenerated
  key numbers against an independent recomputation in-session before
  citing them.
- **Pairwise diff artifacts can be one-directional.** A "specific to one
  branch" output from a custom diff tool may hold only one branch's
  records (e.g. a SURVIVOR-merged `*_only.vcf` whose records all carry
  SUPP_VEC=01 = experiment-only); the other branch's specifics survive
  only in the merged VCF. Confirm directionality from the INFO/genotype
  columns before citing symmetric branch-specific counts, and compute
  the missing direction from the merged callset.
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
  vanishes on the next rerun and the gap returns. Regenerating the module
  tree in place opens the same gap from the other side: the new run
  produces its own outputs but drops analyses only the old run carried
  (custom one-off rules), so a figure the draft cites survives only as its
  docx-embedded copy — verify every cited figure has a live producer in
  the CURRENT tree and carry a missing one as a numbered decision point
  (locate the old artifact or re-adopt the analysis as a module rule),
  never a silent reuse of the embedded image. When one figure's
  content is a STRICT SUBSET of another (extracted profiles already shown
  as a column of the match-evidence figure), drop the subset figure end
  to end — rule outputs, outfiles registration, report inventory, and any
  slide embedding it (point the slide at the superset figure) — two
  figures for one claim cost review attention forever.
- **Multi-panel thesis figures composed from several module outputs are
  thesis-level artifacts, but must stay script-reproducible.** Compose
  them under the output tree's `thesis_figures/` with the compose script
  in `scripts/` and the source data TSVs copied alongside, re-rendering
  only from module outputs. A panel that shows a curated subset of a
  module figure (e.g. protein-impacting genes only) is a curation rule
  the script encodes, never a manual crop — a hand-assembled composite
  vanishes exactly like a hand-rendered figure.
- **Prose and its evidence figures land in one write.** Inserting claim
  paragraphs without their figures ships a figure-less section and
  schedules a second docx surgery (figure insert + renumber + refs);
  produce or regenerate the figures first (module change if needed), then
  write text and images in one pass.
- **The docx keeps its own copy of every embedded image — re-rendering
  the source PNG does not update the thesis.** Re-embed in place by
  swapping the image part bytes (python-docx: `doc.part.related_parts[rId]._blob
  = new_bytes`, then save) and verify md5 media == source; only safe when
  the new PNG keeps the embedded aspect ratio — a new aspect needs the
  inline extent updated or the picture re-inserted. Locate the target
  part by CONTENT, never by `word/media/*` filename: walk body paragraphs
  for the drawing immediately preceding its caption and match the blob
  hash — a user-replaced or re-saved draft renumbers media part names, and
  a name-based swap silently overwrites a different figure (e.g. the
  appendix QC plot).
- **The thesis docx numbers figures with Word fields: caption numbers are
  `SEQ 图 \* ARABIC` field results (附图 uses its own `SEQ 附图` family) and
  some cross-references are `REF` fields on caption bookmarks.** New figure
  captions must be built in that
  same field structure (literal `图 ` run + SEQ field + tab + title), never
  plain text — plain-text captions silently drop out of field renumbering,
  and one F9 / "update fields" in Word/WPS renumbers every SEQ caption and
  clashes with them. Manual renumbering edits the field RESULT text only
  (codes, bookmarks, REF targets stay); afterwards the results must equal
  what a recompute would produce (SEQ count in document order = displayed
  numbers), so the document survives a field update unchanged. Verify by
  listing caption texts in document order and counting `SEQ 图` fields.
- **A new numbered caption — figure OR table — renumbers its SEQ family
  downstream.** 图 and 表 are independent SEQ families: inserting a
  caption into one family renumbers only that family, but its stored
  field RESULT texts of every LATER caption in that family must be
  rewritten to the recomputed numbers, and plain-text in-text refs
  (`（表 4）`) carry NO field and are rewritten by hand in the same pass.
  Audit every `图 N`/`表 N` token first — body-text refs, caption
  paragraphs, AND table cells — then rewrite captions and in-text refs in
  DESCENDING numeric order, each replacement anchored on a unique text
  snippet (paragraph indices shift once you insert). Blanket digit swaps
  are wrong where a ref already points at the wrong figure: repair each
  ref to its true target in the same pass instead of shifting the error
  forward. The new figure gets one in-text ref at the claim it evidences,
  matching the existing （如图 N） convention.
- **In-house-system confirmation analyses belong to the system's own
  section, as 附图 figures.** When a results section is evidenced by
  public data and the thesis also carries an in-house system, mirror that
  section's analyses on the in-house system as appendix figures (same
  pipeline chain) and write their conclusions into the subsection that
  owns the system (e.g. the paired-WES section). The in-house structural
  evidence (e.g. retrotransposition substrate) bridges to that section's
  DNA-consequence test; parking its figure in the public section muddles
  which system each claim describes.
- **Section numbers are Word list numbering, not heading text.** Headings
  get numbers from style-linked numPr (simulate the counters in document
  order to resolve what a heading displays); hardcoded section-number
  citations drift on any restructure — prefer relative wording (上一节)
  or re-derive the displayed numbers before writing them. Before
  trusting any number, enumerate every hardcoded section-number token
  in the body text (regex `\d\.\d(\.\d)*`), resolve each target, and flag
  any target cited under two different numbers — that contradiction
  proves drift. Section-plan filenames carry the same drift: an older
  plan may name the same section under a stale number.
- **When the analysis definition or gene-set version changes, re-mine
  every prose number from the regenerated outputs before re-embedding
  the figure.** A figure regenerated under a new module/gene-set
  definition silently invalidates the z values, correlation r's, and
  percentages the prose quotes from the old version. Ratios often
  survive (e.g. "1.8-fold") while absolute values shift (8.8% -> 10.6%)
  — verify each cited number individually against the new metric TSVs
  and update the prose. If a regenerated metric contradicts a CLAIM
  (e.g. "p53 highest among stem groups" no longer true), rewrite the
  claim to what the data now supports and downgrade any narrative that
  rested on the stale claim; never deliver a new figure alongside
  numbers mined from the old one.
- **Contrast naming does not fix log2FC direction — verify it from the
  generating code/design before any "up in X" claim.** An `A_vs_B`
  contrast's log2FoldChange may mean A/B or B/A depending on the design
  coding, and a GSEA NES sign inherits the ranking's direction: a positive
  NES can mean "up in A" or "up in B". The cheap authoritative chain for
  this repo's pseudobulk/DESeq2 outputs: the design artifact names
  control/experimental explicitly (`compare_design.json` /
  `group_pairs`), and the engine's contrast call fixes the sign
  (`DeseqStats(contrast=["condition", treat, ref])` → log2FC = treat −
  ref, so a `{control}_vs_{experiment}` key reads SECOND-name-up when
  positive) — decode both before trusting either name's token order. When
  the design is not recoverable, ground the direction with a known marker
  gene's per-sample counts. Then state the direction in prose explicitly
  ("中年相对青年上调"). An inverted direction turns the proof into its
  opposite without any number looking wrong.
- **Body citations are Zotero fields; field-bearing paragraphs get span-level
  surgery, never a whole-paragraph rewrite.** In-text 引文 are `ADDIN
  ZOTERO_ITEM CSL_CITATION` fields rendered as superscript [N]; a rewritten
  paragraph silently destroys them, and a plain-text `[N]` loses both the
  superscript and the Zotero renumber link. Assert no fields before any
  whole-paragraph write; otherwise replace text spans between field groups.
  Span surgery must set `run.text` ONLY on runs whose text actually changes:
  python-docx's text setter strips `w:fldChar`/`w:instrText` children from
  every run it touches, so a helper that re-assigns unchanged text to
  "kept" runs flattens SEQ/REF fields in the paragraph all the same
  (tell: text-empty corpse runs left behind; later captions renumber wrong).
  New citations are built by cloning an existing Zotero field group with
  fresh citationID — recipes (extraction, insertion-at-marker, broken-REF
  repair via re-adding the lost bookmark, caption-clone bookmark
  dedup, naming-sweep regex that protects sample IDs):
  `references/docx-field-surgery.md`. Where a chapter's citations are
  plain-text numbered instead (a GB/T 7714 numbered 参考文献 list), new
  entries are numbered by FIRST-CITATION order in reading order and land
  at that position in the list (renumber downstream entries in one
  descending pass); verify each new entry's title/DOI against Crossref
  (`api.crossref.org/works/<doi>`) before inserting, and convert table-note
  author-year citations to the same [N] form in the same pass.
- **Results sections carry design and judgment, not pipeline internals.**
  When methods prose 喧宾夺主, compress the tool-parameter detail (assembly
  models, prior-score names, filter-stage mechanics) to one clause per tool
  while keeping every citation field at its original position, and point to
  the methods chapter only when it actually documents the step. Validation-
  class evidence (附图-level confirmations) is reported in SHORT sentences —
  one evidence point + one figure ref each, no process narration.
- **Inserted prose adopts the document's typography verbatim.** Thesis
  body text is full-width punctuation (，；（）) with ASCII parens only
  inside terms (poly(A), gene symbols); half-width `,;()` in a new
  paragraph reads as copy-paste residue. After insertion, scan the new
  paragraphs for half-width punctuation outside latin terms and fix
  before delivering; the same applies to matching the document's own
  the document's own vocabulary (承接/传导-style terms reused, not synonym-swapped).
- **Bulk-level pathway differences can be composition effects — decompose
  before claiming state-intrinsic regulation.** When a module score (pathway
  z, signature score) differs between groups that ALSO differ in cell-state
  composition (e.g. a deconvolution state fraction), fit score ~ fraction and
  read the residual: a state-intrinsic claim needs the group displaced from
  the fraction-predicted level, not merely a higher bulk score. Report both
  layers (bulk score + residual) in the prose. Cross-method anchors: a
  replicate outlier flagged by one measurement (state fraction) must be
  checked against the other (module scores) — concordant outliers are real
  sample-level differences, discordant ones are method artifacts. Name any
  gene-set overlap between the tested module and the composition signature
  (e.g. E2F/G2M in both) — that correlation is a consistency check, not
  independent evidence.
- **Removal/restructure scope follows the element's design role, not its
  surface label.** Before asking whether to extend a scoped edit (e.g.
  dropping an experimental group) to sibling sections, derive what the
  element does in each: subject, process control, matched normal. A
  load-bearing control makes the scoped instruction obviously local —
  state the boundary and proceed; a question the design already answers
  reads as not understanding the design.
- **A passage that opens a data system's results states the experimental
  design first.** System/起点, groups and what each is control for,
  biological replicates, library/assay — before any validation or result
  claim. Jumping straight into a GSEA verdict is abrupt because the reader
  cannot locate the comparison being made.
- **Every results passage lands a conclusion — figure description alone is
  incomplete** ("就描述了一下图片，有任何结论吗"). Each data paragraph ends
  with the claim its numbers support, tied back to the section's core
  proposition. The conclusion stays inside the section's statistical
  discipline: with n=2 and no significance tests, use descriptive wording
  (ranges, non-overlap, 提示) and never 显著; a non-significant result gets
  no conclusion sentence, and a refit whose per-signature attribution is
  non-identifiable concludes at the family level only. When the passage is
  pure description, the section's discussion paragraphs are not a substitute
  — the reader hits the figure before them.
- **Reanalysis values are OWN values unless the source paper states them.**
  Before writing "consistent with the original study" or promising a
  comparison to it, mine the source paper for the same metric: it may carry
  no numeric values at all (counts only in bar charts without printed
  values) and its verdict may point the other way (paper: "no differences
  among conditions" vs reanalysis: a several-fold gradient). Label such
  numbers as 本研究重分析所得, and when the reanalysis contradicts the cited
  paper's verdict, state the 口径 difference explicitly (counting scope,
  denominator, caller, reference control) in the section or its discussion —
  a silent contradiction with the cited paper is a guaranteed defense-stage
  question.
- **Paste-ready mode.** When the user asks for 修改好的文字 to paste
  themselves (我粘贴一下), they are hand-editing the draft: answer with the
  finished text block first (full-width punctuation), brief notes after,
  and do not write the docx in that mode. Exponents and superscripts
  mangle when copied out of chat/docx (Unicode superscripts collapse to
  baseline) — give the LaTeX form alongside for equation-object insertion.
