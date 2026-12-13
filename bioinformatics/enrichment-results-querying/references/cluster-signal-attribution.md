# Cluster signal attribution over scTE pseudobulk outputs

Companion to SKILL.md §5. Covers the ovaries scTE layout; the same shape
holds for other tissues in the Omics scRNAseq scTE chain (roots under
`<project>/scRNAseq/{diff,function}`).

## Output map

```
diff/pseudobulk/<tissue>/scTE/
  compare_design.json                       # contrast → group → sample lists
  pseudobulk_counts_gene/<tissue>_<Unit>_counts.csv
      # one row per sample_rep: sample, cell_type, n_cells, n_counts, then gene columns
  deg_pseudobulk_gene/deg_<tissue>/<contrast>/<Unit>/<contrast>_<Unit>_DEG.csv
      # gene, cell_type, comparison, baseMean, log2FC, lfcSE, stat, pval, pval_adj, significant
diff/te_profile/te_profile_clusters.csv     # per leiden cluster TE metrics (below)
diff/figures_te/te_dominant_clusters.csv    # TE dominance gates (below)
function/go_kegg/scTE/<layer>/<tissue>/<contrast>/<Unit>/
  go_{up,down}.csv kegg_{up,down}.csv       # species-native ORA (Description-keyed)
  GSEA/gsea.csv                             # human-GMT fgsea: pathway,pval,padj,log2err,ES,NES,size,leadingEdge
  set_focus/<SET>/{ora.tsv, single_panel.*, data_es_curve.tsv, data_ranked_set_members.tsv}
  scripts/                                  # present on previewed (hand-built) units
```

## TE metric semantics (choose before claiming "TE 高表达")

| Source column | Meaning | Confound / caveat |
|---|---|---|
| `te_pct_mean`, `te_norm_median` (te_dominant / te_profile) | absolute TE load | inflated by low gene complexity — check `n_gene_ratio` and `label=collapsed` |
| `te_pct_shift` | TE % shift vs siblings | signed, same confound |
| `fe_vs_lineage` (+`fe_type` hk_norm/raw) | fold vs same-lineage background | `fe_type=raw` means no hk normalization; baseline is siblings, so cross-lineage comparison is invalid |
| `gate_lineage/gate_global/gate_n`, `dominant` | dominance call | `dominant=True` requires ALL gates; `eligible` is necessary not sufficient |
| `label` | te_outlier / typical / collapsed | `collapsed` = TE-high only because few genes detected |

## Unit composition & testability rules

- One leiden cluster may equal one cell-type unit, or several clusters merge
  into one unit (composition visible in te_profile_clusters.csv `cell_type`).
- A carved-out subcluster unit (driver-subset pattern) is ADDITIVE: the
  parent unit's counts still include those cells. Verify by summing the
  member clusters' `n_cells` against the parent unit's counts rows before
  any subcluster-vs-parent comparison.
- An EMPTY `<Unit>/` DEG dir = the unit is absent from one group of the
  contrast (visible as counts rows for only one sample in
  `pseudobulk_counts_gene`). Its age-effect question is unanswerable —
  say so instead of hunting for a missing file.

## Power vs coherence: explaining ORA↔GSEA divergence per unit

When one unit shows "few DEG hits in the set" yet significant GSEA, or the
reverse, attribute it with two measured axes before writing biology:

1. **Unit power** (from the DEG table): gene rows, `baseMean` median, total
   genes with `pval_adj<=0.05`. A low-transcription unit (baseMean median
   ~0–2, hundreds of sig genes where siblings have thousands) cannot get
   genes across the ORA threshold regardless of biology — few ORA hits
   there are a power fact, not a pathway fact.
2. **Set coherence** (members ∩ DEG table): median log2FC, % positive, #
   crossing `|log2FC|>=1 & padj<=0.05`, and leadingEdge size. GSEA on the
   log2FC ranking responds to a coherent mild shift (e.g. 30/61 members
   slightly positive), not to threshold counts.

Interpretation matrix:

| threshold crossers | member coherence | ORA | GSEA | wording |
|---|---|---|---|---|
| many | mixed directions | sig | n.s. | 少数/部分基因驱动 |
| few | coherent mild shift | n.s. | sig | 集合整体温和偏移 |
| many | coherent | sig | sig | convergent evidence |
| few | mixed | n.s. | n.s. | no signal |

Artifact gate: in collapsed/low-complexity units a coherent shift can be
compositional — surviving high-abundance housekeeping transcripts (histones,
ubiquitin, ribosomal) and dissociation-stress / immediate-early genes
(IL6, CXCL8, FOS, CEBPB, NFKB1) dominate the relative abundances and
mimic SASP/衰老 sets whose members are exactly those categories. Check
whether the unit is QC-flagged (decision logs, marker specificity, MT-gene
content); if so, mark the hit "受 QC 混杂、待验证" and anchor the claim on
normal-power units instead.

## Cross-unit shared-pathway scan ("有什么共同变化的通路")

Aggregate across units of ONE contrast, no recompute:

1. Per unit read ORA `Description`-keyed go_{up,down}.csv / kegg_{up,down}.csv
   and `GSEA/gsea.csv`; keep rows padj<0.05; group by (term, direction) —
   ORA direction = up/down table, GSEA direction = NES sign. "Shared" =
   same-direction significant in >= 2 units.
2. Count on PARENT units only. Carved-out subclusters are additive to
   their parent (rules above) — they may confirm a direction but never
   count as independent evidence in the shared count.
3. Keep the two vocabularies separate: species-native ORA Descriptions
   and human-GMT GSEA set names never merge into one "shared" list
   (mapping rule: gene-set-enrichment
   `references/set-focus-rerun-recipe.md` §1).
4. Report grouped by theme with per-term unit counts and strongest padj;
   conclusions only for significant hits. Consistent-but-n.s. GSEA
   directions across many units are a 趋势 record, never a conclusion.
   Units missing inputs are named, not silently dropped.
5. Dump the full per-term x per-unit padj table (TSV/JSON) so every
   number defended in review is traceable; grouping into themes is the
   only step done by hand.

## Re-running missing enrichment for a unit

The generated `.sh` beside any product records the exact command; replay
that shape under the module SIF (`/data/16T/Database/env/function/function.sif`
for `modules/function/bin/*.r` and `pseudobulk_go/bin/ora_vs_gsea.py`) —
bare host python/R lacks the module env. For this chain:

```bash
apptainer exec --cleanenv --bind <data roots> .../function.sif \
  Rscript .../modules/function/bin/gsea.r -m Gene -g <gmt> \
  -i <contrast>_<Unit>_DEG.csv -o <unit function dir> \
  --gene-col gene --value-col log2FC --prefix gsea --min-size 15 --max-size 500
# writes <outdir>/GSEA/gsea.{csv,rnk,png,pdf} + enrichment_plots/
```

For a NEW per-cluster unit use the subset-in-memory driver pattern
(omics-script-engineering step 10, third sanctioned entry); on-disk
example: `make_c18_pseudobulk_deg.py` under the Granulosa_cell_C18 unit's
`scripts/` dir.
