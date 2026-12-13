---
name: scrnaseq-phenotype-evidence
description: Use when adjudicating phenotype claims from scRNA-seq data.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [bioinformatics, scrnaseq, senescence, phenotype, figures]
    related_skills: [gene-set-enrichment, statistical-comparison, figure-labels, reproducible-scripts-in-output]
---

# scRNA-seq phenotype evidence panels

## When to Use

When "does this data really show X" (senescence, cell-cycle arrest,
quiescence, activation) must be answered from scRNA-seq outputs, or when
asked for the marker-checklist / assessment figure that proves or
proves-not such a phenotype.

Adjudicate a phenotype claim (did these cells truly enter senescence /
arrest / activation?) from scRNA-seq outputs, and build the figure that
carries the verdict. Claim-wording discipline (n.s. ≠ no change, burden
of proof) lives in gene-set-enrichment; this skill is the data workflow
and the three figure templates.

When the ask is "how to verify this hypothesis" over stepwise-contrast
outputs (gene-set fold-back axes, LR communication claims), run the tiered
verification campaign in references/hypothesis-verification.md.

## Data location pattern (Omics scRNAseq output tree)

- Per-sample raw: `common/3_raw_h5ad/<sample>/<sample>_{scTE,cellranger}.h5ad`
  — obs carries only `sample_id`.
- Annotated: `common/5_combine_h5ad/<tissue>/<tissue>_scTE_{auto,advanced}.h5ad`
  — `cell_type` + QC/doublet columns, but HVG-subset vars; use for obs
  labels only.
- Full-gene counts: `<tissue>_scTE_merged.h5ad` — raw integer counts, all
  genes (plus TE rows), no cell_type. Join labels by barcode (annotated
  barcodes are a subset of merged barcodes).
- Pseudobulk raw counts per cell_type:
  `diff/pseudobulk/<tissue>/<counter>/pseudobulk_counts_gene/` — per-group
  expression reconstruction and cross-checks (per-cell_type cell counts
  must equal the single-cell subset size).

## Runtime

scanpy runs in an apptainer SIF:
`apptainer exec --bind /data /data/16T/Database/env/scanpy/scanpy.sif python <script>`
— `--bind /data` is mandatory (default binds hide the data tree). Host
miniforge pythons lack scanpy/h5py/anndata; do all anndata work in the
SIF (it also has matplotlib for the figure step).

## Scoring procedure

1. Subset cells by cell_type + sample→group mapping; confirm group
   direction against the DEG design JSON before naming anything
   (control vs experimental).
2. Verify X holds raw integer counts; `normalize_total(1e4)` + `log1p`
   for module scores and marker means.
3. Module scores via `sc.tl.score_genes`; gene sets from
   `/data/16T/Database/Reference/geneset/*.gmt` (human symbols match the
   macaque matrix by pipeline convention).
4. Cell-cycle phase via `sc.tl.score_genes_cell_cycle` with Tirosh S/G2M
   lists. Source: tinyatlas `cell_cycle/Homo_sapiens.csv` (Ensembl IDs),
   mapped with mygene batch POST
   (`curl -X POST https://mygene.info/v3/query -d
   'q=<comma ids>&scopes=ensembl.gene&fields=symbol&species=human'`,
   ~40 ids/call). Validate mapped symbols against canonical markers
   before use: S = MCM5/PCNA/TYMS/FEN1/RRM1, G2M =
   TOP2A/CDK1/NUSAP1/UBE2C/BIRC5/TPX2.
5. A decisive panel needs the CONTRASTING module alongside the target:
   for a senescence score also score quiescence/G0
   (`proliferation_states_human.gmt` `non_proliferative`) and a SASP set.
   Quiescent cell types (pericytes) are non-cycling at baseline — low
   proliferation markers reflect identity, not arrest; only a
   between-group shift is evidence.
5b. scanpy `score_genes_cell_cycle` phase labels overcall cycling in
   quiescent cell types (marginal S-score > 0 reads as "S phase").
   Report score-positivity gating (non-cycling both<=0 / S>0 / G2M>0)
   plus the S&G2M double-positive fraction as the cycling readout; never
   claim an "S phase fraction" from phase labels for such cell types,
   and anchor cycling statements on the double-positive/MKI67 readout,
   not on low-count marker pct shifts (a few cells at TOP2A is
   noise-scale).
   Method citations (use the same set when documenting): Tirosh et al.
   Science 2016 (gene sets + control-gene module scoring), Wolf et al.
   Genome Biology 2018 (scanpy), Butler et al. Nat Biotechnol 2018
   (Seurat CellCycleScoring), Gerdes et al. J Immunol 1983 (Ki-67),
   Coller et al. PLoS Biology 2006 (quiescence/G0), Armulik et al. Dev
   Cell 2011 (pericyte quiescence). Companion doc template: README.md
   next to the assessment figure (method, dual gating numbers, wording
   do/don't, references).
6. Species honesty: genes absent from the feature matrix are recorded
   `absent_from_features` (e.g. CDKN2A in the macaque annotation), never
   zero-imputed or silently dropped.

## Figure templates (one message each)

A. **Marker threshold-check forest**: rows = canonical markers grouped by
   arm (SASP / arrest & senescence markers / proliferation program /
   other), x = log2FC, mark states = significant up / significant down /
   tested n.s. / not tested (n.a.) / not detected, with baseMean + padj
   numeric columns in a right gutter. Group names in the outer left
   margin (figure-labels).
B. **Single-cell assessment 2×2**: cycle-status stacked bars from
   score-positivity gating ("G0/G1 (non-cycling, both <= 0)" / "S score >
   0" / "G2M score > 0"; segments <12% labeled outside the bar) with the
   S&G2M double-positive cycling % annotated between the bars |
   target-vs-contrast module violins with medians + AUC | SASP violins |
   marker dot plot (dot size = % expressing, color = mean expression).
   Phenotype panels show per-group EXPRESSION (pct expressing + mean per
   group), never fold change alone — a log2FC panel cannot show whether
   a marker is even expressed, and that is the question the user asks.
C. **Activation-vs-threshold scorecard**: two tiers side by side — left
   a lollipop of per-cell AUC (P(second group > first)) for the
   phenotype's program scores and markers against a 0.5 no-shift
   reference line, per-group values in a gutter column; right the
   phenotype's DEFINING criteria as a status checklist (supported / not
   supported / not testable), each row carrying its governing statistic
   as plain text, plus a "criteria supported: n/m testable" count. The
   tier contrast IS the verdict: programs shifted right while defining
   criteria stay dark = activated but below threshold ("senescence-like,
   not senescence"). Build it whenever the claim is a gradation
   ("pathway engaged but phenotype not reached") — a distribution panel
   alone cannot show distance-to-threshold.
All: no titles/footnotes, plain-text stat annotations (no bbox), and an
in-script text-collision + canvas-clipping probe printed at save time.

## Statistics discipline

- Effect sizes are the readout: median shift + AUC = P(second group >
  first); per-cell p-values are descriptive only (pseudoreplication —
  n animals = 1 per group, cell-split reps are not replicates). State n
  cells per group on the panel, n animals in the caption.
- scipy AUC direction: `mannwhitneyu(a, b).statistic/(n_a·n_b)` =
  P(a > b) — flip for P(b > a) (see statistical-comparison).

## Enrichment conclusion wording (signature ≠ process)

Gene-set enrichment/GSEA supports only a directional shift of that set's
transcripts. Conclusions say "XX 特征基因集位移/XX 特征升高回落", never
"XX 程序激活 / 过程被激活" (user-enforced). Wording mechanics:
- Verb collocation: "上调/回落" pairs with 特征; "回升/回落" pairs with
  基因表达. Functional/process-named sets (extracellular matrix
  organization, inflammatory response) take "相关基因的表达" as the
  subject — never "基质组织特征…回升".
- Conclusion sentence pattern (thesis results): 干预 → 效应 → 可逆性 →
  one boundary sentence. E.g. "卵巢切除诱导 X 相关基因的表达显著上调,
  卵巢移植后其表达显著回落,呈可逆性变化。上游触发因素有待研究。"
- Per-test significance honesty: when ORA is significant but GSEA is
  borderline/n.s. on one side, state each test separately
  ("ORA 显著,GSEA 边缘水平") — never a blanket "显著". Names of
  consistency claims ("与自然衰老方向一致") name their evidence source
  (this dataset's contrast vs literature) and add verified citations for
  background claims.
Named-set traps:
- HALLMARK_INTERFERON_ALPHA_RESPONSE = type-I IFN-stimulated genes; it is
  NOT synonymous with "antiviral/inflammatory program activated". The
  trigger is unidentifiable from enrichment: endogenous nucleic-acid
  sensing (viral mimicry — in scTE projects, TE derepression is a prime
  candidate), sterile stimuli, other STAT1/2-IRF drivers; never infer
  actual infection.
- HALLMARK_EMT in mesenchymal cells (fibroblasts) = ECM/motility gene
  shift, NOT an epithelial-to-mesenchymal transition event.
- HALLMARK_TNFA_SIGNALING_VIA_NFKB: the pathway is "TNF-α signaling via
  NF-κB" — write "TNF-α 经 NF-κB 信号通路", never "TNF-α/NF-κB" (ligand
  and downstream TF are not parallel entities). Transcripts only; no
  TNF-α protein/cytokine-level claim.
- Enrichment does not establish pathway activity, protein levels, cell-
  fate change, or causality; mechanism statements are "提示" only.

## Deliverables

Figure (png+pdf) + per-cell TSV + summary TSV + rerunnable script under
`<unit>/scripts/` (reproducible-scripts-in-output); the rerun command is
the apptainer line above.