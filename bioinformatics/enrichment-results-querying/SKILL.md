---
name: enrichment-results-querying
description: Use when checking enrichment results or attributing signals.
version: 1.0.0
author: hermes-curator
license: MIT
metadata:
  hermes:
    tags: [bioinformatics, enrichment, go-kegg, scrnaseq, pathway-analysis]
    related_skills: [expression-pattern-interpretation, thesis-results-writing]
---

# When to use

- "这些富集结果里有显著的 X 通路相关富集吗" over a directory tree of enrichment outputs (clusterProfiler-style `go_*.csv` / `kegg_*.csv`, e.g. Omics pseudobulk scRNAseq `function/go_kegg/` output)
- Any "find theme Y across all cell types / comparisons / layers" question over precomputed enrichment tables
- "有共同变化的通路吗" — which pathways change consistently across cell types of ONE contrast
- "结合 cell_communication 和 set_locus_chain 能发现什么假说" — joint ligand-receptor / gene-set chain hypothesis screening (`references/cell-communication-chain.md`)

# Procedure

## 1. Map the tree before scanning

`find ROOT -type f | head` plus a file count, and `head -2` one CSV to read the columns. Typical axes: gene-set layer (`all` / `te` / `gene`), tissue, comparison (`A_vs_B` in the dir name), cell type, then `{go,kegg}_{up,down}.csv` + plots + the generating `.sh`. The comparison direction lives in the dir name — record it before interpreting anything.

## 2. Scan programmatically, never by grep of filenames

Run `scripts/scan_enrichment_theme.py ROOT --pattern <regex>` (or the equivalent os.walk + csv.DictReader loop in execute_code). Requirements of the scan:

- Match against the `Description` column with a broad synonym regex, not one keyword. Aging-type themes live under senescence/longevity/telomere wording; immune themes under "immune network", "antigen", etc. Report the UNIQUE matched terms so the user can judge semantic relevance.
- Print total rows scanned and total hits — grounding for any "N of M" claim.
- Parse with `csv.DictReader` (quoted Descriptions contain commas), never `split(',')`.
- The script's `--out` JSON dump keeps per-hit `celltype`, `direction` and `geneID` — aggregate and attribute drivers from the dump without re-reading CSVs. Path context aligns to the last four components, so ROOT may be any ancestor of the unit dirs.

Default aging-theme pattern: `aging|ageing|senescen|longevity|telomer|lifespan|age[- ]related|老化|衰老`.

## 3. Filter and aggregate

- Significance = `p.adjust < 0.05` applied explicitly in code. Result CSVs commonly include non-significant rows; never assume the pipeline pre-filtered.
- Layers (`all`/`gene`/`te`) re-run the SAME contrasts on different gene universes. The same term in `all` and `gene` is ONE finding with per-layer padj — do not count duplicated layers as independent evidence.
- Aggregate/sort/dedupe in code, not in your head.

## 4. Report

Conclusion first (有/无 + significant hit count), then significant hits grouped by comparison/cell type with `padj`, raw p, gene count and GeneRatio per line; non-significant theme terms get only the unique-term list; full hit dump goes to a scratch JSON whose path you state. End with caveats (next section), then offer the table export — and, for significant hits, offer pipeline set_focus figures (rerun recipe: the `gene-set-enrichment` skill's set-focus-rerun-recipe reference).

## 5. 跨 cluster / 单元归因("是不是某 cluster 更明显,会不会是其它 cluster")

A comparative question over ONE contrast — the deliverable is one evidence
row per cluster/DEG unit, sorted, not per-unit prose. Full output map and
metric semantics: `references/cluster-signal-attribution.md`.

1. **Testability first.** Count rows per sample in
   `pseudobulk_counts_gene/<tissue>_<CellType>_counts.csv` BEFORE promising
   a unit's result: a cell type absent from one group of the contrast has
   an EMPTY DEG dir and no contrast exists for it — report that as the
   answer for that cluster, not as missing work.
2. **Know the unit composition.** DEG units may merge several leiden
   clusters; a carved-out subcluster unit (e.g. `*_C18`) is ADDED while the
   parent unit still contains those cells. Verify composition by summing
   cluster n_cells against the parent unit's counts rows. Attribution
   needs the split (parent minus subcluster); subcluster-vs-parent alone
   misattributes in both directions.
3. **One metric across all rows.** Same gene-set universe, same statistic
   (e.g. fgsea NES/padj from `GSEA/gsea.csv`), same direction; aggregate
   and sort in code; mark merged/untestable units explicitly.
4. **Name the covariate's metric.** For "TE 高表达": absolute TE load
   (te_pct / te_norm_median) vs lineage-relative fold (fe_vs_lineage)
   rank clusters differently; absolute load is inflated by low gene
   complexity (label=collapsed). State which one backs the claim.
5. Resolve group → sample mapping from `compare_design.json`; when a group
   holds one donor whose reps are pseudo-replicates, use padj to RANK
   across units only — never as population-level inference.

## 6. 跨对比回补(rescue)筛查

"存在回补的通路吗" over an intervention tree with a perturbation
contrast plus a rescue contrast (e.g. OVX vs control, then transplant
vs OVX): a pathway is rescued when the SAME cell type × DB term has
p.adjust < 0.05 in the perturbation contrast AND p.adjust < 0.05 in the
OPPOSITE direction of the rescue contrast. Merge per cell type only —
never across cell types. Before claiming anything, verify the
annotation-identity premise: all contrasts' DEG must come from ONE
per-tissue pseudobulk run off the joint h5ad — same `cell_type` strings
and the same cell-type dir set under every contrast. "Same cell type"
still means different animals' cells per contrast (single-donor groups);
say so in prose. Writing it up: the rescue contrast's baseline is the
perturbed group, not the healthy control, so "restored to baseline" is
untested; rank by padj only. Working screen (term table with
age/young-OVX consistency columns):
`<project>/function/go_kegg/<counter>/<mode>/<tissue>/rescue_pathways/`
with `scripts/find_rescue_pathways.py` (luanchao_mulatta Uterus).

## 7. 跨细胞类型共同变化筛查("这个对比里有共同变化的通路吗")

Shared = same `(DB, Description, direction)` with p.adjust < 0.05 in >= 2
cell-type units of ONE contrast. Deliverable: shared terms grouped into
themes, not a per-unit listing.

1. Scan every unit's four ORA tables + `GSEA/gsea.csv` (§2 discipline),
   keying hits as `(db, Description) -> direction -> unit -> (padj, p,
   Count, GeneRatio)`; print rows scanned as grounding.
2. Count PARENT units only. Carved-out subcluster units (`*_C6`, `*_C18`,
   `*_C16`, ...) are additive to their parent (§5.2) — counting both
   inflates a shared theme with the same cells twice. Report parents-only
   unit counts, then check the subclusters separately as agreement
   evidence.
3. GSEA has two tiers: "共同显著" only when the SAME set has padj < 0.05
   in >= 2 units; a set with same-sign NES across many units but padj >=
   0.05 is 方向一致的趋势 — label it as trend and keep it out of
   conclusions and figures.
4. Report: themes with unit counts and per-unit padj/Count lines, most
   significant hit first; dump every shared hit to a scratch JSON and
   state its path; units without tables are named as untestable, never
   silently dropped.

## 8. 细胞通讯链 + 基因集链联合假说

"结合 cell_communication 和 set_locus_chain 能发现什么假说": evidence
units are judge_table rows with binom_padj < 0.05 (never single LR edges),
backed by double-significant GSEA reversals in `_overview` per set × cell
type. Full procedure, artifact checks and wording boundaries:
`references/cell-communication-chain.md`.

# Pitfalls

- up/down means the term is enriched among the up (or down) DEG set OF THAT COMPARISON — it does NOT mean "the pathway rises with aging". The Omics pipeline's DE orientation is fixed and checkable: `modules/scanpy/bin/pseudobulk.py` runs pydeseq2 `DeseqStats(contrast=[condition, treat, ref])` with ref = `control_group_name`, treat = `experimental_group_name` (taken from the unit's `compare_design.json`), so positive log2FC / "up" = up in the EXPERIMENTAL group. In prose always name the direction explicitly (e.g. "中年相对青年上调"); resolve which group is which from `compare_design.json`, never from the `A_vs_B` contrast key's word order alone. (Verified word order in the luanchao_mulatta trees: `<ref>_vs_<treat>` — "up" means higher in the SECOND-named group — a safe default for cross-contrast merges; still confirm from `compare_design.json` before written claims.)
- A theme significant only in intervention contrasts but not the pure age contrast is a finding, not a defect — report where the signal actually sits instead of forcing the expected comparison to carry it.
- The `te` layer often yields no significant theme hits simply because its gene universe is smaller; say "te 层无显著条目" as a fact about the layer, never as absence of the biology.
- Sort the report so the most significant hit leads the summary — a padj=5e-4 pathway buried under padj≈0.04 noise reads as uniformly weak.
- Narrow keyword sets silently miss the theme's canonical vocabulary (senescence for aging, longevity for lifespan); always print the unique matched terms so missed/over-matched wording is visible.
- ORA–GSEA divergence on the same set is a real finding, not a contradiction, and it reads in BOTH directions. Thresholded ORA significant + GSEA n.s. = few set members cross the DEG threshold while the rest do not move (the non-movers dilute the running ES) — name the drivers and say "由少数核心基因驱动的局部信号". ORA n.s. + GSEA significant = few threshold crossers but a coherent mild shift across many members — before writing "通路激活", decompose the unit: (a) power proxies from the DEG table (gene count, baseMean median, total padj<0.05 genes) and (b) set-member coherence (median log2FC, % positive, # crossing threshold). A unit whose power is collapsed (baseMean median ~0–2, tens of sig genes vs thousands elsewhere) can produce coherent-shift GSEA from compositional/dissociation-stress artifacts — leadingEdge dominated by histones, ubiquitin, ribosomal or immediate-early genes in a SASP/衰老-like set is the signature; downgrade such hits to "待验证、受 QC 混杂" and prefer normal-power units' evidence. Detail + probe recipe: `references/cluster-signal-attribution.md`.
- GO/KEGG map membership does not encode sign: pathway maps mix positive and negative regulators (KEGG cellular senescence includes proliferation/p53-axis genes such as CDK1/CCND1/MDM2). Never write "通路被激活" from enrichment alone — write "通路基因整体偏向…上调,以 X 类基因为主".
- Two enrichment universes share one output tree: `go_*.csv`/`kegg_*.csv` are species-native (e.g. rhesus `mcc#####`) clusterProfiler ORA keyed by `Description`, while `GSEA/gsea.csv` and `set_focus/` use human-symbol GMT set names (e.g. `KEGG_CELLULAR_SENESCENCE`). Grep each with its own vocabulary and never cross-compare padj between them — a term 'missing' from kegg_up.csv under its human set name is a vocabulary mismatch, not absence of the pathway.
