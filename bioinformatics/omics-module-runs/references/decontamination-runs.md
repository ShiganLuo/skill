# decontamination 模块实跑单(scRNA-seq merged h5ad 去环境 RNA)

Module README (`modules/decontamination/README.md`) is the parameter authority;
this sheet is the project-integration run book (luancao_mouse-style output
trees: `5_combine_h5ad/<tissue>/<tissue>_scTE_merged.h5ad`).

## Analysis口径 — reuse across tissues unless the user overrides

| key | value | why |
|---|---|---|
| `est_gene_min_umis` | 500 | estimation-set gene filter (total UMI ≥ 500); module README records these as the project's Intestine trial取值 |
| `min_rho` | 0.05 | PER-ROUND gate: a cell whose that-round ρ is below this stays uncorrected that round; refit rounds can still subtract a round-1-clean cell once its residual ρ clears the gate, so the reported round-1 ρ understates actual removal |
| `rounding` | `round` | NOT `floor` — subtracted expectations are tiny fractions and `floor(integer − ε)` = `integer − 1`, so EVERY gene carrying any contamination expectation loses ≥1 UMI and low-expression genes are zeroed en masse (floor run: median detected genes 2338→449 while model-attributed removal was only ~17%). `round` keeps the integer contract and zeroes only genes with expectation ≥ 0.5. `floor` appears in old receipts/READMEs as the trial value — it is wrong, change it (口径-change rule in parent skill) |
| `refit_rounds` | 1 | refit on collinear sources ratchets shared-lineage subtraction (expected ~29% → actually removed 50.6% across rounds). Use 2 only once source granularity is verified coarse AND rounding=round; then refit round 2 doubles as the residual estimate fig1 needs |
| `per_sample` | true | sources = sample×Leiden cluster, catches sample-prep-layer contamination |
| `batch_key` | `sample_id` | Harmony batch for the embedding |
| `min_source_cells` | 20 | module default |

## Mode: label-free is the ONLY mode (annotation input removed from the tool)

The engine derives source classes from its own Leiden clustering of the counts
(normalize → log1p → HVG → scale → PCA → Harmony → kNN → Leiden; `-q` sets
resolution). The annotation-input interface (`-a`/`-k`, `h5ad` config key) was
REMOVED after its failure mode below; if the user asks for annotation-driven
sources again, that is an interface re-add (see the interface-change rule in
the parent skill) and the coarse-lineage requirement below applies.

## Source-label granularity: choose `-q` by profile-collinearity scan

ρ excludes only same-label sibling sources; sister clusters with
near-identical profiles mix across labels and get counted as contamination, so
shared lineage transcripts are subtracted from the cells that own them. Pick
the resolution BEFORE the real run:

1. build the label recipe ONCE (normalize → log1p → HVG 3000 → scale → PCA 50
   → Harmony → kNN 50) and evaluate several Leiden resolutions
   (0.2/0.3/0.5/0.8/1.0) on the same graph;
2. per resolution compute cluster×gene profiles summed over ALL genes, then
   log1p(CP10k) profiles and pairwise Pearson; report max pair correlation and
   count of pairs ≥ 0.95 (measured shape: 36 fine clusters → 48 collinear
   pairs; 18 coarse clusters → 5 pairs);
3. accept the finest resolution whose max pair correlation < 0.95; if none
   qualifies, take the least-bad one, report the residual collinear pairs and
   the cell fraction they carry, and expect over-subtraction to concentrate
   there;
4. whole-tissue log profiles correlate ~0.8 even across lineages — only
   > 0.95 pairs are the sister-cluster problem, so don't chase the baseline.

Profile accumulation pitfall: when summing CSR chunks, coo row indices are
chunk-local — map through global row ids (`np.repeat(np.arange(r0, r1),
np.diff(indptr[r0:r1+1]))`) or every profile silently becomes a mixture and
correlations collapse toward 1.

## Validation panels design (per tissue)

Checked via `table/panel_stats.tsv` (label × panel × stage detection + p50
panel UMI; the delivered figure set carries no panel figure by design —
panel figures were pruned, evidence lives in the table):

- **污染示踪 panels** (must DROP on host labels after correction): genes
  exclusive to the tissue's abundant lineages. Pick tracers for the tissue's
  abundant lineages from known markers and the top-UMI clusters. Lung set: T_cell, B_cell,
  Myeloid, AT2_surfactant — droplet ambient RNA is dominated by lysed-cell
  transcripts (Young & Behjati 2020), and in lung the AT2 surfactant genes
  (Sftpa1/Sftpb/Sftpc/Sftpd) are the classic ambient source.
- **身份面板** (must NOT collapse on the owning label — over-subtraction
  guard): own-lineage markers per major population (Lung: AT1, Endothelial,
  Fibroblast, Ciliated, Club identity panels).
- Every panel gene must exist in the counts `var` — check before running;
  missing genes are warned and dropped.
- Marker panels of dual role (AT2_surfactant is tracer AND identity) are fine —
  read them per label in panel_stats.tsv.
- Panel names look like cell types but are gene-set keys; say so when the
  figure/table is presented to readers who assume annotation.

## Run invocation

Config: `scripts/decontamination_config.json` (panels inlined as dict — the
module schema types `panels` as `dict`, the file-path form may fail validation).
Launcher per `omics-module-runs` procedure (systemd-run escape).

## Figure scheme (delivered figs must show effect or process)

- fig1 `fig1_contamination_rho`: TWO stacked violins per label — before
  (round-1 ρ) top, after (final `rho_residual`) bottom; shared label order
  (by before-median descending), shared 0–1 y scale, x labels on the bottom
  panel only. Degenerate-pair check: with `refit_rounds=1` the residual equals
  ρ and the panels plot identical data — either run ≥2 rounds (so the residual
  is a real post-correction estimate) or drop the before/after claim.
- fig2 `fig2_umap_effect`: ONE embedding (input counts), left per-cell ρ,
  right per-cell removed-UMI fraction (1 − after/before), both 0–1. Healthy
  reads as: hot spots co-locate (Spearman on corrected cells), right weaker
  than left overall.
- Paired before/after UMAPs are NOT evidence — each UMAP carries its own
  layout noise and Procrustes-aligned per-cell displacement showed zero
  correlation with ρ. Panel bars, gene feature plots and panel heatmaps were
  tried and pruned at the user's request: keep the minimal set, evidence
  beyond fig1/fig2 lives in `panel_stats.tsv`.

## Delivery + verification判据 (module README §2.3)

Outputs under `<outdir>/<tissue>/`: `decontaminated.h5ad` (merged-shaped
counterpart — X = layers["counts"] = corrected integer counts, obs/var copied,
consumable as a merged drop-in), `table/` (contamination_per_cell,
contamination_per_cluster, panel_stats, umap_coords), `figure/` fig1–fig2,
`run_summary.json`, receipt `decontamination_run.sh`.

Before reporting:
1. contamination panels on host labels fall to ~0 after correction
   (panel_stats before/after);
2. tracer panels drop on their hosts in every label, not just one (read the
   panel table across all labels);
3. fig2: removed-UMI-fraction hot spots co-locate with ρ hot spots on the
   shared embedding (Spearman on corrected cells is the numeric check);
4. identity panels preserved on their owning labels (report every home
   keep-rate, flag any < 0.9);
5. `contamination_per_cluster.tsv` — ρ median per label identifies the heavy
   labels; report them and their cell counts.

Over-subtraction audit — run after EVERY decontamination run:

(a) ground truth first: tracer-panel BEFORE values measure the real ambient
    load; total UMI removed must be the same order (a few %), never an order
    of magnitude above it;
(b) total removed fraction AND median detected genes before→after, then SPLIT
    the removed total into Σ(n_i·ρ_i) (model-attributed) vs the remainder
    (rounding/clip loss — a floor-artifact run doubles the removal); bin cells
    by ρ and compare median removed vs median ρ: corrected cells must read
    removed ≈ ρ, and cells below the per-round gate must read removed = 0
    exactly (gate sanity). Low-ρ corrected cells with removed ≫ ρ means the
    rounding convention, not the model, is eating counts;
(c) classify each corrected cell's `top_external_source` into sister-lineage /
    junk / cross-lineage — sister+junk dominating means the subtraction is
    shared expression, not contamination; a cluster whose dominant external
    source is a > 0.95-collinear sibling is being stripped (expect its removed
    fraction near 0.8–0.9);
(d) `rho_residual` vs ρ and run_summary EM convergence — refit rounds subtract
    cumulatively, and hitting max_iter means β wandering in unidentifiable
    directions and being re-subtracted every round;
(e) identity panels per sister label in `panel_stats.tsv`, not just per major
    lineage.

Remedy ladder when the audit fails: coarsen source granularity (scan above) →
rounding=round → refit_rounds=1 → only then engine surgery (merge collinear
labels, or a single-ambient-pool model). User preference: discuss口径 changes
before re-running.

- Panel-table signals can be genuine co-expression, not contamination: an AT2
  panel row of 239 p50 Myeloid UMIs was 238/239 one shared gene (Lyz2; the
  specific myeloid genes were 0) — verify at gene level before calling it
  residual.
- Citation honesty: DecontX models one native profile plus a SINGLE ambient
  pool (no sister cross-attribution); this engine is a multi-source cross-label
  mixture whose over-subtraction mode is structural. "DecontX-adjacent" needs
  that qualifier when 引用.
