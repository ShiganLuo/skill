# Cross-cell composite figures: one gene set across all units

Trigger: "同一个通路/基因集在不同细胞的表现" — cross-unit comparison
figures for ONE GMT set within ONE contrast. The deliverable is a figure
SET with one shared cell order, not a per-unit rerun.

## Data (read-only; never recompute enrichment)

- Per-unit `set_focus/<SET>/`: `ora.tsv` (k/K + padj per direction),
  `data_ranked_set_members.tsv` (gene, rank, log2FC, stat, pval,
  pval_adj, in_set, ora_hit), `data_es_curve.tsv` (position, running_es).
- Per-unit `GSEA/gsea.csv` row: NES, pval, padj, ES, size, leadingEdge.

First build ONE contrast-level verdict TSV (cell_type x ora_up/down
k/K/padj x gsea NES/pval/padj/size, one row per unit) and deliver it at
the contrast root (`set_focus_verdicts.tsv`). Every number defended in
review comes from that table; it is also the input the schemes read.

## Scheme menu — present options first, draw after the user approves

Figure schemes are a reviewed deliverable: offer the menu with each
scheme's message and cost, then wait for the pick (the user reviews
figures before accepting them).

| Scheme | Shape | Message |
|---|---|---|
| A per-unit stats overview | rows = units (NES desc), ORA up / ORA down padj heat-strip columns directly beside the y-axis names (in-cell `padj = …`, grey + `ns` when n.s.), then a NES lollipop panel (stem 0->NES, filled = GSEA significant / open = n.s., no value labels); gene-set-name header, one shared legend covering every encoding, row gate keeps only units with a significant ORA side | one page carrying the per-unit verdict with ORA visible per cell |
| B member log2FC heatmap | rows = union of members significant (pval_adj<0.05) or ora_hit in >=1 unit, columns = all units in scheme-A order; winsorized log2FC (+-3) diverging scale; top annotation rows aligned to columns = NES / GSEA padj / ORA up padj; row-side bar = # units with ora_hit (up list); missing gene-unit cells in a neutral gap color | which genes drive, consistent drivers across cells |
| C rank-fraction locus small multiples | per-unit panel: running ES curve over a member barcode strip, x = rank/N; shared y across panels; bold panel letter + cell name as identity; barcode two-level (ora_hit up-list members dark, others light); one compact stat line per panel `NES … | GSEA padj … | ORA padj …` | enrichment shape: few-gene peak vs whole-set drift |
| D member log2FC violin | one violin per unit (same order), median = thin short gray dash; top annotation rows = NES / GSEA padj / ORA up padj / ora-hit count | distribution-level coherent shift |
| E evidence matrix | rows = units, columns = GSEA / ORA up / ORA down; cell color = signed -log10(padj) (GSEA sign = NES sign), capped at 3; EVERY cell prints its values (GSEA: NES + padj; ORA: k/K + padj), significant ones bold/dark | one-page per-unit verdict incl. ORA-GSEA divergence |
| F ORA x GSEA synthesis | one point per unit: x = NES (zero line), y = ORA up -log10(padj) (threshold line at -log10(0.05)); red/blue direction, filled/open = GSEA significant; GSEA padj annotated per point | JOINT encoding of both evidence families (few-gene-driven vs coherent-shift vs convergent vs none) |

## Conventions (standing)

- ONE cell order across every figure (gsea NES descending), stated in
  the README; subcluster units may appear but never count as independent
  evidence in prose.
- The summary figure's header is the GENE SET name (set_locus_chain
  convention) — the one sanctioned in-figure title for this class; the
  user wants the pathway identifiable from the figure itself. The shared
  legend must cover every encoding (red/blue direction blocks, grey =
  n.s., filled/open = significance); a legend missing an encoding draws
  "图例不完善".
- Companion data TSV per figure, same basename; compute-then-plot split
  (write TSV first, plot reads TSV) so replot never recomputes and reruns
  change no numbers.
- Same-dir README 方法口径 doc: statistic definitions (NES, padj, ORA
  k/K, rank fraction, log2FC direction), significance gating, the two
  ORA-GSEA divergence modes, single-donor caveat, winsorize note, data
  provenance list.
- Significance gating (final, after review): ROW-level gate plus
  element-level `ns`. A row is drawn only if at least one of its
  statistics passes the gate (ORA up or ORA down padj < 0.05);
  all-n.s. rows are not drawn ("连ora都不显著的细胞没必要绘制") but stay
  in the companion TSV behind a drawn flag. Within a drawn row,
  non-significant elements are flat grey blocks carrying their value plus
  an `ns` tag; significant elements carry the direction colour with the
  value (`padj = …`) printed inside the block (set_locus_chain annotation
  convention). Rows missing inputs (absent from one group of the
  contrast) are excluded and NAMED in the README.
- **Stats completeness (user requirement).** Every drawn unit prints its
  NES, GSEA padj and ORA padj — n.s. included; annotating
  values only on significant units draws the "缺乏信息" rejection.
  Significance rides on encoding (fill / weight / color), never on the
  presence of the number. A user-requested lean single figure may trade
  one printed statistic for its encoding (e.g. GSEA padj as filled/open
  endpoints instead of numbers) — only on explicit instruction, and the
  README then names where the printed value lives. The set must also
  carry at least one view that INTEGRATES ORA with GSEA per unit
  (scheme F); a set that only juxtaposes them (scheme E alone) draws
  "为什么没有综合 ora 和 GSEA 信息".
- **One shared style across the set** (a mixed set draws the "缺乏审美"
  rejection): DejaVu Sans (font 9 / ticks 8 / annotations 7.5-8),
  direction palette red `#C44E52` / blue `#4C72B0`, neutral `#8C8C8C`,
  diverging log2FC colormap `#4C72B0 -> #F7F7F7 -> #C44E52`; spines
  left+bottom only, light dashed grid on value axes;  numeric format = NES 2 decimals, padj 2-significant-digit scientific
  below 0.01 else 3 decimals, ORA as k/K; right-aligned numeric columns; bold panel
  letter anchors on small multiples (bold ONLY there — axis labels stay
  regular weight); fill the canvas. Full house rules:
  scientific-figures.

## Pitfalls

- Never align units on absolute rank: gene-universe sizes differ per
  unit, so the same set's members sit at incomparable ranks — the shared
  axis is rank fraction (rank/N) only.
- One significance encoding per figure (filled-vs-open XOR marker size);
  encoding padj twice is the redundant-encoding rejection.
- Small-multiple ES panels share y-limits whose range must cover the
  GLOBAL curve min/max across panels — per-panel autoscale hides clipping
  in quiet panels.
- Vision verdicts miscount rows on dense matrices; verify row/panel
  counts from the data TSV, not from a vision report.
- A gene absent from a unit's ranked table is "not measured", never
  log2FC = 0: draw it in a neutral gap color and exclude it from cluster
  fill.
- `ora_hit` in the members table is the UP list only (engine
  `ora_hit = in_set & up`); per-unit "ORA hit" annotations therefore
  equal ora_up_k and miss down-side threshold members. Label the mark
  up-side, or extend to both sides explicitly and say so in the README.

## Pipeline form (after the user settles on one figure)

Scheme A ships as rule `function_pseudobulk_cross_cell` (engine
`bin/cross_cell_overview.py`) — see SKILL.md "Cross-unit composite
figures" for paths, config keys and the byte-identical acceptance check.
It is the non-chain counterpart of `set_locus_chain`; generate it per
non-chain comparison by explicit targets, and keep only the chosen
figure's code.
