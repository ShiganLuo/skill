# h5ad cluster identity interrogation

Recipe for "X号cluster是什么细胞身份 / 为什么被注释成Unknown" questions on
pipeline-produced h5ad (Omics scanpy auto output and similar). Report in
Chinese, plain text — no markdown layout.

## Environment

- No scanpy needed: `python -m pip install h5py anndata` into the
  Hermes-managed python gives enough (AnnData IO + numpy + scipy). Run probe
  scripts as files via terminal (`python <script>`); the execute_code kernel
  is a separate interpreter and will NOT see packages installed from within
  it on later calls.
- Read with `backed='r'` first (files run 500-800 MB): inventory `obs`
  columns (leiden, cell_type, llm_label, QC metrics), `obsm` keys (X_pca,
  X_pca_harmony, X_umap), `uns` keys, `raw` shape, and
  `raw.var['gene_type'].value_counts()` before any full read.

## Order of operations

1. **Read `uns['rank_genes_groups']` FIRST.** It is the annotator's actual
   DEG input (`rg['names']['<cluster>'][:50]`). Any audit of "why this
   label" starts from what the LLM was shown, not from your own
   recomputation.
2. **Recompute in the pipeline's feature space, never on `adata.raw`
   verbatim.** Check `raw.var['gene_type']` and grep the run log
   (`log/group/scanpy/<tissue>/scanpy_auto_<flavor>.log`) for `TE filter:`
   and `DEG: filtered` to learn which features the pipeline excluded at
   HVG/DEG time. The scRNAseq pipeline swaps the filtered mask onto
   `adata._raw` only for the `rank_genes_groups` call and restores it
   before saving, so the stored raw contains everything — recomputing DEGs
   on it verbatim answers a question the pipeline never asked and will
   contradict the stored annotation.
3. **Identity evidence, per candidate cluster** (exclude TE + rRNA +
   misc_RNA/snRNA/snoRNA + MT features first):
   - Signature mean-expression table (mean x1000 / % cells expressing) over
     curated lineage marker sets, plus correlation of the cluster's mean
     profile against every other cluster's — the top correlation names the
     lineage skeleton. Report absolute values alongside correlations.
   - **Per-cell co-expression test** — the discriminator between a real
     low-content subpopulation and ambient noise: fraction of cells
     expressing >= 2 of N lineage-core genes. Ambient contamination gives
     scattered single-gene hits; a real subpopulation co-expresses the
     program (>= 80% at >= 2-of-12 is typical) with clean negatives for
     every other lineage (oocyte/OSE/immune/endothelial markers all ~0).
   - When one lineage program is present but attenuated (all marker means
     roughly half of the donor cluster's, correlations ~0.85+ to a
     granulosa/cumulus-style anchor), report it as a low-RNA-content
     SUBPOPULATION of that lineage, not as noise — attenuation is the
     signature of low content, absence of co-expression is the signature of
     noise.
   - Spatial claims from kNN composition in `X_pca_harmony` (chunked cosine
     matmul; no sklearn needed), not UMAP centroid distance — UMAP distorts
     global geometry.
   - `pandas.crosstab(leiden, sample_id, normalize='index')` for sample
     skew; a strongly single-sample cluster suggests batch/ambient origin.
4. **Low-RNA-content trap.** At ~1.3k genes/cell, MT + rRNA/SRP features
   plus megabase-long protein-coding genes (AKAP9, SYNE2, MACF1, ANK2,
   ZDBF2 — one captured fragment counts the gene as detected, so long genes
   skew positive exactly where content is lowest) dominate the top DEG list
   and push the annotator to Unknown/low_quality even when the cluster is a
   genuine low-content subpopulation of an annotated lineage. Judge identity
   by the co-expression test and signature correlation after excluding
   those features — never by the stored top DEG list alone.

## Specificity ceiling: which clusters have a real identity at all

When the user doubts an annotation, the fastest triage is not per-gene marker
arguing but a genome-wide specificity ceiling per cluster. On the FULL gene
matrix (`adata.raw`), per cluster compute
`mean(cluster) / max(mean over all other clusters)` for every gene, keep genes
detected in >= 20% of that cluster's cells, then count how many clear 2x / 3x /
5x and name the top-scoring gene. Store cluster x gene mean and detection-pct
frames once (pickle) and reuse them for every follow-up question.

Reading the result:

- A cluster with many genes >= 3x is a real type; the top gene names its
  identity and can be cited.
- A cluster with 0-1 genes >= 3x has no identity of its own — it is
  over-clustering of a sibling. Report it as such instead of hunting for a
  label that fits; the fix is a merge into that sibling, and the label itself
  is usually still the right word.
- The metric is computed against ALL other clusters, so a genuine sub-state
  whose sibling shares its whole program scores low even when the biology is
  real. When that happens, recompute the ratio against the nearest sibling
  only and judge on the axis that DOES differ — do not conclude "no identity"
  from the global number alone.
- Contrast two candidate splits with the same ruler: a split supported by many
genes at 2-100x is a cell-type split; a split where every identity gene sits at
~1x and only one functional axis (ECM level, cycling) moves is a state split.

## Wrong-label / label-swap audits ("cluster X 确定不是 Y 吗")

When the user challenges an EXISTING annotation, the question is whether the
label sits on the right cluster — a label swap between sibling clusters is
the common failure. Audit with the scanpy container
(`apptainer exec --bind /data/16T:/data/16T
/data/16T/Database/env/scanpy/scanpy.sif python <script>` — explicit src:dst
bind; host conda envs have no scanpy and `conda activate` crashes in
non-interactive shells anyway). Three-part evidence, all from the one file:

1. `pd.crosstab(leiden, cell_type)` — is the mapping 1:1, and which cluster
currently holds the challenged label? Print this FIRST; the question is
usually about label placement, not label existence.
2. `sc.tl.score_genes` per candidate lineage across ALL clusters (mean
score per leiden is compact evidence), plus a per-cluster mean x detection-
pct table (`df.groupby('leiden')[genes].mean()`, `(X > 0).mean()`) for the
marker panel. Detection PCT discriminates better than mean: MYH11 at 98-100%
of cells is smooth muscle regardless of what the label says.
3. `sc.tl.rank_genes_groups` stored in `uns` for the challenged cluster's
own top DEGs, then pairwise DE (wilcoxon, one sibling group vs another) to
name what actually separates them.

Verdict rule: judge by the challenged lineage's DEFINING functional program,
not by contractile-genes-alone similarity. Sibling mural clusters (smooth
muscle / myofibroblast / theca externa myoid / pericyte) ALL express ACTA2,
TAGLN, TPM1/2, CALD1 — and RGS5, PDGFRB, MCAM are shared across the whole
mural continuum too, so none of those arbitrate between them. Discriminate on:
theca = the steroidogenic program (STAR/CYP17A1/CYP11A1 detection pct);
pericyte = KCNJ8 / ABCC9 / COX4I2 high (K-ATP channel subunits +
cytochrome-c-oxidase subunit, the pericyte-enriched half of the pair) with
MYH11 / CNN1 / DES low; mature smooth muscle = MYH11 / CNN1 / DES / KCNMA1 /
ITGA8 / DMD / PGM5 / SVIL / NEXN high with KCNJ8 / ABCC9 / COX4I2 low;
myofibroblast = a contractile program WITH the DCN / IGFBP5 / SFRP1 or
COL1A1 / COL3A1 matrix program on top. A cluster with ~1% CYP17A1/CYP11A1
detection is NOT theca externa however contractile it is — and the cluster
currently holding the "smooth muscle" label may be the one carrying the wrong
end of the swap.

Absence of CSPG4 or NOTCH3 is NOT evidence against pericyte: both are lowly
expressed and drop out heavily in 3' droplet data. Argue from the genes that
DO fire (the K-ATP pair, the mature-SMC module), never from a missing marker.

## The report's own evidence is not self-verifying

Two ways a pipeline-produced evidence trail misleads, both worth checking
before quoting it back at the user:

- **Evidence / differential plots render scaled mean expression, not
  detection.** A gene at 50-57% of cells in the target cluster paints the same
  pale dot as a gene at 2%, so a panel captioned "negative controls — expected
  absent" can be showing genes that half the cluster expresses. Always recompute
  detection pct and mean from the matrix before repeating any "absent in X"
  claim, and when the user says the evidence "is not obvious", this scaling is
  usually the reason — plot pct (or pct + mean together) instead.
- **Vision reads of UMAP expression panels are unreliable for expression
  claims.** A vision pass reports a gene as "concentrated in the target
  cluster" for a marker detected in 6% of its cells (per-panel colour scales
  flatter sparse signal, and two passes over the same panel contradict each
  other). Never repeat a panel's expression claim — present or absent —
  without recomputing mean/pct from the matrix.
- **Reasoning strings in `table/audit_report.json` are written against the
  cluster numbering of an EARLIER iteration.** The auto pipeline renumbers
  leiden clusters between iterations, so quoted specificity values and
  "cluster 5 expresses…" statements may describe a different cluster than the
  final `annotation_report.tsv` row. Re-derive every number you cite from the
  final h5ad; never copy a specificity figure out of the reasoning text.

Module-score subtleties when the user proposes a phenotype-pair hypothesis
(e.g. synthetic vs contractile VSMC):

- Run module scores on the FULL gene matrix (`adata.raw.to_adata()` with the
  relabeled obs attached, log-normalize counts), not on the HVG-subset X the
  auto h5ad stores — the subset silently drops panel genes and skews scores.
  The user WILL call this out. Genes absent from the full matrix are simply
  unmeasurable in that flavor; list them rather than imputing.
- "Synthetic VSMC" requires BOTH halves: contractile apparatus DOWN and the
  synthetic program UP (MMP2/MMP9/BGN/SPP1/CTHRC1/POSTN + proliferation). A
  cluster with full MYH11/CNN1/MYOCD detection and zero MKI67 is NOT
  synthetic, however much ECM it co-expresses — report it as a
  matrix-producing / myofibroblast-like state with the residual contractile
  program intact, and name the specific synthetic markers that DID and did
  NOT fire. ECM-family overlap (COL1A1, FN1, IGFBP5) is shared vocabulary,
  not evidence of phenotypic switching.

Report the recommended relabel mapping (per leiden cluster) and offer to
apply it via the manual-relabeling workflow above.

## Reporting

Lead with the identity verdict and its quantitative evidence (top
correlations, co-expression fraction, key marker table). State QC
caveats (low genes/cell, high rRNA share) as properties of the subpopulation,
not as a dismissal — dismiss only if the co-expression test fails.

## Manual relabeling

When the identity is established and the user asks to fix the label in place:

- Import the pipeline module FIRST (`sys.path.insert(0, ...modules/scanpy/bin);
  import scRNAseq`) so `ad.settings.allow_write_nullable_strings = True` is
  set exactly as in production runs. Writing such an h5ad without it dies
  midway (`allow_write_nullable_strings is False ... key 'gene_barcode' of
  /raw/var`) and TRUNCATES the file in place — the h5ad is then unreadable
  ('obs doesn't exist') and only the `.bak` saves you. Always write to a
  `.tmp` path and `os.replace` onto the target, never in-place over the
  only copy.
- Read fully (NOT `backed='r'`) in the relabel script — a backed reader
  returns `raw.X` slices with degraded dtypes that break sparse ops and make
  hash comparison of the written file fail. Full read costs one pass of the
  500-800 MB file; that is the cheap option.
- Rewrite ONLY `obs['cell_type']` and `obs['llm_label']` (keep both in sync —
  downstream tooling may read either), re-cast as `category` and run
  `cat.remove_unused_categories()` so vacated labels (e.g. the old Unknown)
  disappear from downstream plot legends, and add a `quality_note` column on
  the relabeled cells recording the evidence and the fact that it is a manual
  override, so a later LLM annotation pass is distinguishable from human
  curation.
- Backup to the NEXT FREE `<h5ad>.bakN` before the first write (existing
  `.bak`/`.bak2` hold the only copies of earlier label states — pipeline
  runs and previous corrections leave them there; never overwrite one), then
  verify by re-reading both: hash X and raw.X (sparse → sort_indices → md5
  over data/indices/indptr; DENSE arrays hash their raw bytes — the auto
  h5ad's X is a dense scaled matrix and a sparse-only hasher crashes on
  it), allclose on every obsm, and label-equality on every non-target
  cluster. Report "labels changed on N cells, matrices untouched" only
  after that comparison passes. Match the original's storage compression on
  every rewrite — CHECK `h5py.File(p)['X'].compression` first: some pipeline
  h5ads store X uncompressed, and a gzip rewrite then shrinks the file
  (harmless, hash-verified); only rewriting a compressed original without
  `compression="gzip"` balloons it ~4×.
- Build the rename mapping from the file's OWN label set (value_counts on
  obs first, refuse with an error listing unmapped labels rather than
  silently leaving stragglers). For display-name canonicalization follow the
  same rule the pipeline's `_canonicalize_cell_type_wording` uses: modifiers
  first, head noun last, spaces, subtype qualifiers kept, biology untouched.
  Sanity-check the LLM panel names before copying them forward — a name like
  `Perivascular smooth muscle cell pericyte` reads as two cell types; when
  the markers say one lineage (RGS5/KCNJ8/PDGFRB → pericyte), name it that
  one lineage and record the reasoning in quality_note. The user approved
  batch renames across every *_auto.h5ad in a delivery once the mapping is
  shown — apply the same mapping to all files for cross-file consistency,
  and skip-when-already-canonical so reruns are idempotent.
- Vacated category colors: deleting the `uns['cell_type_colors']` map (when
  present) and letting the plotter rebuild it avoids stale color/label
  pairings after a rename.

## Regenerating plots after a manual relabel

Plots under `<output>_auto_reports/plot/` are NOT regenerated by rewriting
obs — rerun the pipeline's own plotter against the relabeled h5ad inside the
scanpy container (`apptainer exec --bind /data/16T
/data/16T/Database/env/scanpy/scanpy.sif python <script>`):

- `plotter.plot_annotate(adata, marker_file="", annotate_group="leiden",
  annotation_keys=["cell_type", "llm_label"], has_rank_genes="rank_genes_groups"
  in adata.uns)` redraws the two annotation UMAPs; `annotate_rank_genes_groups.png`
  and `annotate_deg_dotplot.png` come out identical because they render
  `uns`, not labels — say so instead of implying the DEG view changed.
- `plotter.plot_markers(adata, annotations)` needs the per-cluster
  `annotations` dict (cluster_id → cell_type + key_markers); rebuild it from
  the LAST iteration's `annotations` in `table/audit_report.json` — the
  per-cluster key_markers the annotator actually recorded are the source of
  truth for marker panels (annotation_report.tsv's marker column is not the
  same list). Override the manually relabeled cluster's cell_type and replace
  its key_markers with the genes that justified the call so the panel shows
  the evidence. The title gathers all clusters of a type (e.g.
  `Granulosa_cell [C2, C8, C15]`) and highlights the target in red.
  NEVER hand-roll a substitute (top-N DEGs, own subplot grid): the pipeline
  plotter has a house style (grey background cells, sorted Reds expression,
  per-panel colorbar, centroid labels, Cluster ref panel with palette-matched
  highlights and legend) the user expects — a homemade version drops markers
  and breaks style. Read `plot.py` before writing any plotting code.
- A relabeled cluster whose key_markers were recorded under the OLD label
  keeps those markers in audit_report.json; `plot_markers` unions all markers
  of the same cell type, so they leak into the new type's panel (contractile
  genes invading a fibroblast panel). When a cluster changes lineage family,
  derive new key_markers from its own top DEGs MINUS the old lineage's
  program genes, set them in the annotations dict, and write the same change
  back to `table/audit_report.json` (backup first) so report, marker panels
  and h5ad labels never disagree.
- Refresh `table/annotation_report.tsv` after any relabel (cluster / n_cells /
  cell_type / per-sample pct / top markers from `rgg`) — the pipeline wrote it
  with the old labels.
- Long-running container jobs: launch via terminal with `background=true`
  and wait on the session — the 600 s foreground cap kills a full
  read-plot pass of a 700 MB h5ad.
- When presenting results, load the regenerated PNGs and check the legend
  yourself before claiming success; a vacated category lingering in the
  legend is the visible signature of an unfinished relabel.

## UMAP legibility: "cells are missing from the plot" / "the cluster is scattered"

Two recurring questions about these plots are rendering artifacts or known
biology, not data problems — verify before diagnosing:

- **Small populations are often plotted but invisible.** These plots use
  `sc.pl.umap` defaults (~1 px/point at 40k cells, no size parameter, no
  zorder control), so a 200–300-cell population sitting in a 0.4-UMAP-unit
  blob reduces to a 1-px sliver, easily painted over by later-drawn large
  clusters. Verify presence from `obs['cell_type'].value_counts()` plus the
  group's UMAP coordinate range (min/max of X_umap columns), never by
  eyeballing the PNG. If the user wants them visible, plot the subset alone
  or add a `size` parameter to the pipeline's `_umap` wrapper — do not
  "fix" the data.
- **A cycling cluster smeared across ONE lineage compartment is real
  biology**, not an annotation error: proliferation (MKI67/TOP2A) is a
  continuous state, so early-phase cells of a lineage sit near their
  compartment of origin and late-phase cells group together — one leiden
  cluster with a tight main blob and a thin tail. Check: single leiden
  cluster, high cycling-gene mean, kNN distance profile (tight median, long
  tail). Cell-cycle regression is default OFF in auto mode (enabling it
  collapsed cluster structure on real data), so expect the tail in delivered
  h5ads. Two DISCONNECTED patches in different lineage territories are the
  opposite case — a chimeric cluster (next section), not a smear.

## Chimeric cluster: one leiden, two lineages (state programs merge them)

A state label appearing in two disconnected UMAP patches usually means ONE
leiden cluster holds TWO lineages merged by the shared state program (cycling
genes dominate kNN). The bare state label is also the user-rejected naming:
a state is not an identity — always name `<state> <lineage> cell`
("Proliferating glandular epithelial cell"), never `Proliferating cell`.

1. Confirm: `crosstab(leiden, cell_type)` puts the label on one cluster; its
   stored top DEGs are all state genes (MKI67/TOP2A/HMGB2...), no lineage.
2. Split the cluster's cells by kmeans (k=2, fixed seed) on `X_umap`; assert
   part sizes and reuse the IDENTICAL split code in every later step so the
   parts cannot drift between relabel and plot regeneration.
3. Verdict per part in the standard evidence order (Order of operations
   above): mean-profile correlation to every cluster's mean, lineage marker
   mean/pct, co-expression >=2-of-N. UMAP neighborhood does NOT name lineage
   — a part sitting next to macrophages can be stromal (immune markers ~0).
4. Relabel per CELL via "Manual relabeling" below — a cluster-keyed override
   cannot express two labels inside one cluster.
5. Render panels for the mixed cluster via synthetic group ids ("11a"/
   "11b"): copy the split into a temporary obs column, build the annotations
   dict per group id, call `plot_markers(..., cluster_key=<temp col>)` with
   the split ids present in canonical_map/supplement, and `plot_annotate` as
   usual; split annotation_report.tsv and audit_report.json
   `iterations[-1].annotations` into the same pseudo-ids (backup the audit
   first) so report, panels and labels never disagree.
6. Watchpoint: the pipeline's cluster-keyed reannotate reads ONE label per
   leiden cluster and collapses mixed clusters on its next run — re-verify
   split labels after every scanpy_reannotate pass.

## Stray-point cleanup on annotation UMAPs ("混进别细胞的杂点去除")

The user points at an annotation PNG and asks to remove points of one label
sitting inside another cell type's territory. Deliverable is a cleaned figure
in house style; the h5ad stays untouched unless the user asks for a data-level
fix (then use the manual relabeling workflow above). Driven by
`scripts/umap_stray_cleanup.py`.

### Procedure

1. Check how labels were assigned first: `pd.crosstab(leiden, cell_type)`.
   1:1 means per-cluster annotation, so a "stray" is a cell of one cluster
   lying in a foreign UMAP neighborhood; per-cell assignment scatters labels
   a different way. This decides what stray can mean.
2. Detect strays from coordinates + labels, never from the PNG: kNN (k=30)
   over `X_umap`, stray = neighborhood majority label differs from the
   cell's own label. Record each removed cell's neighborhood majority label —
   it names where the cell actually sat.
3. Compare removal strictness side by side (one multi-panel figure, removed
   counts in the titles) before committing. Removing only strongly isolated
   cells (same-label neighbor fraction below ~0.3) leaves visible interface
   mixing; plain majority-disagreement also cleans the inter-cluster
   interleaving and keeps every cluster outline whole. Reject any rule that
   eats a notch out of a cluster shape.
4. Re-render through the pipeline plotter on the subset (`ScanpyPlotter._umap`,
   figsize (10,6), `legend_loc="right margin"`, fontsize 9,
   `legend_fontoutline=1`) — never hand-roll, per the house-style rule above.
   The subset keeps `uns['<label>_colors']` and the categorical dtype, so
   label↔color pairing survives; drop unused categories only when a type
   disappears entirely.
5. Match the original PNG's resolution before overwriting: render once,
   measure the width (`matplotlib.image.imread`), rescale
   `dpi = dpi × orig_width / new_width`, render again. `bbox_inches="tight"`
   makes figsize×dpi unreliable and report figures are not all saved at the
   plotter's 300-dpi default.
6. Deliverables: cleaned PNG at the original path, the untouched original
   beside it as `<plot>_original.png`, removed barcodes as
   `table/<plot>_removed_strays.tsv` (barcode, original label, neighborhood
   majority, same-label neighbor fraction). Report counts per (original label
   → majority label) pair, state plainly that this was plot-level only, and
   offer the data-level alternative (relabel workflow).

### Pitfalls

- Vision output is unreliable for naming which colors are scattered where —
  two passes over the same PNG contradict each other. Compute strays from
  labels + coordinates; use vision only to verify the before/after pair.
- `sc.pl.umap` derives point size from n_obs, so re-rendering a subset shifts
  dot size; below ~2% removed it is invisible, above that pin `size` to the
  original figure's effective value.
- Removing cells from the plot does not fix the annotation. If a stray pattern
  is large enough to matter biologically (whole subpopulations, not interface
  pixels), the fix is a relabel in the h5ad, not a cleaner picture.

### Data-level stray removal ("在数据层面清除")

When the user confirms a data-level fix, the operation is CELL REMOVAL (subset
the barcodes out), not relabeling — the labels were right, the cells just sat
in foreign territory. Driven by `scripts/h5ad_stray_removal.py`.

1. Backup-first gate (see SKILL.md): h5ad → `.bak<N>` at the next free N —
   pipeline reruns already leave `.bak`/`.bak2` behind, never overwrite one —
   and BOTH annotation UMAPs (`annotate_umap_cell_type.png` and
   `annotate_umap_llm_label.png` carry identical labels; both get re-rendered)
   → `*_original.png`. Verify backup sizes before touching anything.
2. The removed-barcodes TSV from the plot-level run is the input and the audit
   trail. Reuse it — re-detecting with a rule different from the plot the user
   approved makes figure and h5ad disagree.
3. Subset `ad[~mask].copy()`, then explicitly re-assign every `uns['*_colors']`
   from the pre-subset object: subsetting drops the color maps in some
   anndata versions and the re-render palette silently shifts.
4. Same write mechanics as "Manual relabeling" above (nullable-strings
   opt-in, `.tmp` + `os.replace`, gzip compression). Then re-render both
   annotation UMAPs via the pipeline plotter with the resolution-matching
   procedure from the plot-level section.
5. Read back and verify before reporting: shape = n − removed, every removed
   barcode absent, all label categories still present, `uns` colors equal.
   Report per-(label → neighbourhood-majority) removal counts and name every
   backup file.
6. After cell removal, `uns['rank_genes_groups']` and the DEG/marker report
   plots describe the PRE-removal cell set — say so and offer to recompute
   instead of letting the report look self-consistent. Likewise, the parallel
   flavor files (`*_cellranger_auto.h5ad` and `*_scTE_auto.h5ad` share cells
   and labels) now disagree — report it and offer the same removal there.

## Refreshing DEG after cell removal ("重跑DEG")

When the user asks to re-run DEG on the filtered cell set, recompute with the
SAME pipeline step that produced the stale artifact — replicate the auto-mode
DEG call; do not reach for a different entry point. Driven by
`scripts/deg_refresh.py`.

1. Read the pipeline source for the exact call before writing anything
   (`modules/scanpy/bin/scRNAseq.py`, the auto DEG step): auto mode runs
   `sc.tl.rank_genes_groups(adata, "leiden", method="wilcoxon", use_raw=True)`
   and, when the run used `--skip-te`/`-x`, temporarily swaps `adata._raw` to
   the TE/structural-RNA-filtered copy (`gene_type` not in
   TE/rRNA/misc_RNA/snRNA/snoRNA) for that call only. Mirror the swap — the
   feature-space rule above applies verbatim. Mirror the GROUPING key of the
   stale result too (auto used `leiden`); a per-cell_type table is a separate
   deliverable to offer, not a substitute.
2. Do NOT use the `de` subcommand for this: `mode_de` groups by `condition`
   when that column exists, skips the TE raw swap, and writes its h5ad
   without compression — silently different semantics from the artifact being
   refreshed.
3. Export the full ranked table
   (`sc.get.rank_genes_groups_df(adata, group=None)`) to
   `table/deg_rank_genes_groups_<group>.tsv`. The report figures show only
   top-5 per group; the TSV is the actual deliverable.
4. Re-render ONLY the DEG figures through the pipeline plotter:
   `plot_annotate(marker_file="", annotate_group="<group>",
   annotation_keys=[], has_rank_genes=True)` redraws
   `annotate_rank_genes_groups.png` and `annotate_deg_dotplot.png` and
   nothing else — uns changes leave the annotation UMAPs untouched.
5. Same write mechanics as "Manual relabeling" (backup-first gate,
   nullable-strings opt-in, `.tmp` + `os.replace`, gzip compression).
   Verify by read-back: shape equals the filtered set, `names.dtype.names`
   covers every cluster, and a cluster's top-5 names match that cluster's
   `top_markers` in `table/annotation_report.tsv` — the annotator's report
   was built from this DEG list, so agreement is the end-to-end check.
