---
name: te-expression-analysis
description: Use when judging scRNA-seq TE signals or subcluster units.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [bioinformatics, scRNA-seq, TE, scTE, derepression]
    category: bioinformatics
    related: [scrnaseq-post-clustering-qc, expression-pattern-interpretation, scientific-figures, reproducible-scripts-in-output]
---

# TE expression evidence in scRNA-seq (scTE)

Judge whether a cluster's "TE 高" is genuine transposon derepression, a
compositional artifact, or technical background — and carve subcluster DEG
units when a claim must be tested at cluster granularity.

## When to Use

- "这个 cluster TE 为什么高 / 是不是 TE 去抑制 / 与文献 Alu·L1 报道为何不一致"
- Verifying a te_dominant / te_outlier cluster from the scTE te_profile module.
- Testing whether a phenotype (senescence, SASP, stress) couples to TE-high clusters.
- Building per-subcluster DEG/function units the scanpy_pseudobulk rule did not produce.

## Procedure

1. **Orient from te_profile outputs** (`diff/te_profile/te_profile_clusters.csv`,
   `diff/figures_te/te_dominant_clusters.csv`): per cluster te_abs_median,
   te_pct, fe_vs_lineage, n_gene_ratio, gates/labels (collapsed / te_outlier /
   dominant). Classify the claim: SHARE-high (te_pct) vs ABSOLUTE-high
   (te_abs_median vs siblings) — they are different phenomena.
2. **Decompose the share before anything else.** TE share = TE/(TE+gene):
   compare absolute TE UMI medians AND gene UMI medians against sibling
   clusters. High share + unchanged absolute TE + halved genes =
   compositional inflation of a low-RNA cluster — report as "低转录亚群",
   never as "TE 激活". A real derepression raises absolute TE output.
3. **Family composition test** (what drives the TE signal): per-family
   absolute output and share, target vs siblings. Identical composition
   (ratio ≈ 1 across Alu/L1/L2/MIR/ERV) = constitutive background scaled;
   genuine derepression shows SELECTIVITY (young AluY/L1PA/L1HS, or a
   specific family). Data source: merged h5ad `var["gene_type"]=="TE"`
   rows, `var["family_id"]` for families.
4. **TE–gene coupling diagnostic**: Spearman ρ(te_umi, gene_umi) per
   cluster. ρ≈0.7+ = TE reads ride pre-mRNA (constitutive); broken coupling
   plus low genes = TE signal decoupled from the cell's transcription
   (compositional/background-dominated).
5. **Ambient RNA estimate** (marker/soup-share model): full method doc
   with formula, tracer-selection rules, worked numbers and limitations:
   `/data/16T/luosg/output/luanchao_mulatta/scRNAseq/docs/ambient_rna_estimation.md`
   (read it before adapting to a new tissue/cluster). Core: ρ =
   tracer_umis / (gene_total × soup_share); tracers = markers of cell
   types NOT in the target population (drop tracers the target genuinely
   expresses, or ρ inflates uniformly); **soup_share over ALL cells**
   (ambient = whole suspension) — cluster-subset denominators inflate ρ
   several-fold (0.59–0.93 vs true 0.14–0.21, a known trap). ρ large
   everywhere ≈1 → check denominator scope first.
6. **Doublet/death exclusion**: doublets sit at ≈2× median UMI/genes — a
   low-UMI cluster cannot be doublets by construction (show the ≈2× line
   as visual proof). Dying/atretic cells: mito fraction + BAX/CASP3/TP53.
7. **Contrast DEG at cluster granularity**: clone the unit driver
   (make_*_pseudobulk_deg.py pattern: subset leiden via `.isin()` on a
   comma-separated --cluster, then the module's aggregate_pseudobulk +
   run_pydeseq2), run under `apptainer exec --cleanenv --bind /data/16T
   /data/16T/Database/env/scanpy/scanpy.sif python <driver>`. Then the
   function chain under function.sif: `go-kegg.r` → `gsea.r` →
   `ora_vs_gsea.py` (-u up_genes.txt -d down_genes.txt -c GSEA/gsea.csv -s
   <set>), same params as sibling units.
8. **Scope discipline** (user correction): when the question anchors on one
   cell type's output dirs ("Granulosa_cell_C18 …会不会是其它cluster"),
   the scope is that cell type's SIBLING SUBCLUSTERS — not other cell
   types. Sweeping other cell types is scope creep the user will reject
   ("我没让你看其它细胞"). Confirm before widening.
9. **Statistical honesty**: merged-unit significance usually reflects power
   (the union of subcluster hits); subcluster ORAs lose padj after the
   split. Claim significance at the merged level, decompose qualitatively
   ("mainly cluster X contributes"). Prefer ORA/gene-list evidence when
   GSEA NES is ≈1; never rank clusters by differences between
   non-significant NES values.
10. **Deliverable placement**: analysis figures/TSVs land in the matching
   unit dir under the pipeline output tree
   (`function/go_kegg/.../<contrast>/<unit>/`, scripts/ beneath it) — not
   a standalone analysis/ scratch dir; the user relocates them otherwise.
   Cross-unit / cross-tissue aggregates land at the shared ancestor of the
   involved units (e.g. `diff/pseudobulk/TE_aging_commonality/` with
   scripts/ + a README stating direction conventions), never inside one
   tissue's tree.
11. **Persist methods as documents**: when the user asks how a metric was
   computed, re-verify every quoted number with a probe run (chat memory
   is not evidence) and write a method doc under the output tree `docs/`:
   formula, selection rules, worked numbers, limitations, reproduction
   paths, references. Method docs ship with literature citations —
   verify each against PubMed before writing (venue/year from memory
   drifts); a home-grown method is labeled self-derived rather than
   papered over with adjacent citations. Pre-verified citation anchors
   (title + PMID) for common methods: `references/method-doc-citations.md`.
12. **Cross-contrast commonality** (aggregating TE DE over multiple
   contrasts, e.g. aging + ovariectomy + rescue arms): harmonize direction
   FIRST — the comparison string is `ref_vs_treat` with
   log2FC = log2(treat/ref), so flip each contrast's sign to a common
   reading direction (positive = aged/OVX arm) before any counting; a
   rescue/reversal contrast gets the same flip so positive still means
   aged-side-high, and rescue-consistent reversal = sign opposite to the
   aging direction. Count at nominal padj<0.05 (TE family effects are
   5–30%, the strict flag is the gene threshold); test pooled direction
   bias with a two-sided exact binomial over up/down counts, computed in
   lgamma log-space — `2**n` overflows float at thousands of tests. Map
   subfamily → family/class from the rmsk GTF (`rheMac10_rmsk_TE.gtf`
   gene_id/family_id/class_id attributes; subfamilies hitting >1 pair get
   flagged AMBIGUOUS, not guessed). Report four layers: per
   contrast×cell-type sig counts; family medians + per-contrast up/down
   counts; the CORE list = subfamilies significant with consistent
   direction in ALL aging contrasts (≥2-contrast overlap is mostly
   contrast-specific noise; only the core is a stable claim); rescue
   reversal rate for that core. State the pseudo-replicate design (single
   animal per arm, 3 subsample reps) as a nominal-only caveat.

## Composition shift vs derepression adjudication

When the question is "TE 变化是去抑制还是细胞组成更替", run this staged
test on the named cell type's SISTER SUBCLUSTERS (step 8 scope; other cell
types are out of scope unless the user widens it):

1. Subcluster the cell type, TE genes excluded from HVG (TE must be an
   overlay dimension, not a clustering driver — scanpy-scrnaseq-reclustering
   Pitfall 32). Sweep leiden resolution (e.g. 0.2/0.3/0.5) and cite a
   composition shift only if its direction is stable across the sweep —
   a shift seen at one resolution can be a clustering artifact. Save a
   labeled h5ad carrying RAW counts for the retest step.
2. Composition × sample table: cell count and per-sample share per
   subcluster. Proportion tests are nominal-only and the table must carry
   the single-animal (n=1 per group) caveat in its own row — group-level
   trend wording only.
3. Share decomposition (step 2) per subcluster, not just per cluster:
   high share + unchanged absolute TE + halved genes = low-transcription
   subcluster, not TE activation.
4. Retest the original contrast WITHIN each subcluster (step 7 unit
   driver). Verdict rules:
   - composition shift: intra-subcluster signal vanishes AND subcluster
     proportion shifts in the same direction as the whole-unit signal;
   - derepression: consistent absolute-TE change persists within the same
     subcluster across samples;
   - mixed: report layered — never force a single label.
5. State-axis test (pseudotime): build DPT on the harmony embedding,
   root chosen by marker-score panels (define a healthy-like and a
   damage/senescence-like panel for the lineage; anchor the direction with
   the data — the rooting panel's score must be monotone along the axis,
   and report honestly when the second panel is not). Then:
   - if subclusters occupy DISJOINT pseudotime intervals (pairwise MWU),
     subcluster replacement IS state replacement, and every pooled
     TE-vs-axis association is composition-confounded — re-test within
     subclusters before claiming an axis-linked TE effect;
   - compute TE-vs-axis associations in layers (pooled / per sample /
     per subcluster): a pooled association that vanishes within
     subclusters is compositional, one that survives within a subcluster
     is a within-state component;
   - the low-transcription subcluster is the built-in negative control
     for share shifts: if the te_share–axis association is STRONGEST
     there, the share rise is a denominator artifact as predicted.

Deliverables follow steps 10–11 (unit dir + scripts/ + methods README;
the README carries the conclusion AND its derivation chain — verdict
criteria, the numbers behind each inference, per-figure conclusions —
not just method definitions).

When the verdict overturns direction claims in existing tables, figures
or docs, propagate corrections per artifact type: living method docs get
an inline dated correction; audit/review records keep their original text
and gain a dated annotation (judgment-column change plus an appended
summary item) — never silently rewrite a historical review; figures and
slides are separate artifacts whose labels get flagged for regeneration,
not quietly edited around.

## Pitfalls

- Never infer one cluster's TE behavior from a merged cell-type DEG unit —
  siblings dilute it exactly the way the merged Granulosa unit diluted
  C18. Carve the cluster with the unit driver before concluding.
- The pipeline DEG `significant` flag is the gene threshold (|log2FC|≥1 &
  padj<0.05); typical TE family/subfamily effects are 5–30% and stay
  False even at padj 1e-12, but a minority of rows (low-baseMean
  subfamilies, high-expression ERV-int fragments) does pass it — never
  report "zero significant TEs" without a pandas count. Read TE tables by
  padj + effect size directly.
- 10x 3' polyA capture is blind to the literature's TE-derepression signal
  (free Pol III Alu RNA, L1 5'UTR): scTE counts mostly intronic/pre-mRNA
  fragments. A mismatch with Alu/L1 literature is a detection-scope gap,
  not a contradiction — say so instead of over-interpreting.
- go-kegg.r fetches KEGG REST online; with egress blocked it dies AFTER
  writing GO outputs and up/down_genes.txt — run it tolerant (`|| echo`)
  and continue to gsea.r/ora_vs_gsea.py, which work offline on the local
  gmt. The rhesus kegg_*.csv stays missing until network returns.
- Long apptainer pydeseq2 jobs have been SIGKILLed in terminal background;
  the same run succeeds in foreground in ~1 min. Prefer foreground for the
  unit driver, or verify the DEG.csv exists before chaining.
- Figures from this workflow inherit the house figure spec
  (scientific-figures): QC panels = per-cell violins (te_umi / ambient ρ /
  gene_umi) with the ≈2×-median doublet line as exclusion proof.
- A QC figure's claims must each be visible in their own panel (TE level /
  ambient ρ / doublet exclusion) — one composite "it's fine" figure with
  a prose caption gets rejected panel by panel.
- Parse the pseudobulk DEG CSVs with pandas, never positional awk:
  `pval_adj` is empty on independent-filtered rows, shifting every field
  after it, so `awk -F, '$9=="True"'` on `significant` counts 0 while
  pandas (NaN-aware) finds hundreds — a silent undercount that masquerades
  as "no significant TEs".
- Never trust a direction label written in an existing table, figure or
  doc: anchor the sign convention empirically first (recompute per-cell
  group means for 2–3 known markers — e.g. granulosa: CDKN1A/SERPINE1/
  CASP3 aged-up, CYP19A1 young-up — and correlate the DEG log2FC against
  per-cell log2 group ratios). A whole doc set, including reviews that
  claim to have "cross-validated" the sign, can carry a uniformly flipped
  reading; the correction then spans every downstream artifact (roadmap,
  methods doc, review logs, figures, slides).
- Check family direction PER TISSUE before writing a cross-contrast
  commonality claim — one family can flip between tissues in the same
  contrast set (Alu: up with ovary aging, down in every uterus contrast);
  merging the two into a single sentence is exactly the claim that gets
  struck.