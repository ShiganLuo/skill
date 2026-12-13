# UMAP Re-embed & Figure Refresh Recipe

Use when X_umap must change (embedding params, artifact-locus removal from
HVG/PCA) and the change has to propagate to every figure that carries UMAP
coordinates — WITHOUT touching clustering, labels, or LLM annotation.

## Step 0 — triage the complaint

"分散过度 / 太散" has three candidate layers; quantify each first:
1. Embedding params: `sc.tl.umap(min_dist=0.1, spread=0.8)` is hardcoded in
   scRNAseq.py — min_dist 0.1 makes tight islands with large gaps. Fix =
   re-embed at `min_dist=0.5, spread=1.0`.
2. One type in several distant islands: run
   `scripts/cluster_label_evidence.py` before touching any label (see
   `annotation-error-patterns.md` "Label-dispute evidence").
3. Figure composition: point size (scanpy auto = 120000/n_obs), right-margin
   legend width, saved extent. Fix = render tweaks only.

Only (1) justifies a re-embed. Confirm scope with the user before a re-embed
that also excludes genes from HVG/PCA (that changes the embedding stack, not
just the layout). When rebuilding the stack (drop artifact genes -> PCA ->
harmony -> neighbors -> umap), FREEZE the stored `uns['neighbors']['params']`
(n_neighbors, n_pcs — often auto-detected, e.g. n_pcs=24) instead of
re-detecting, and keep the pipeline's UMAP params unless the user asks
otherwise; leiden/labels/DEG stay frozen (computed on the old stack).

## Scope table — which figures go stale when X_umap changes

| stale (re-render) | safe (leave alone) |
|---|---|
| `annotate_umap_<col>.png` (cell_type, llm_label, …) | `evidence/*.png` (dotplot+table, no UMAP) |
| `cluster_umap_leiden.png`, `cluster_umap_sample_id.png` | `annotate_deg_dotplot.png`, `annotate_rank_genes_groups.png` |
| `marker/*.png` (all of it: per-type panels, `all_cell_types_top_marker.png`, `marker_dotplot.png`) | `cluster_pca_variance_ratio.png` |
| | `iteration_*/` snapshots — historical record of that round; keep as-is |

## Driver — one process, one h5ad load

Run inside the scanpy container (`/data/16T` is NOT auto-bound):

    apptainer exec --bind /data/16T /data/16T/Database/env/scanpy/scanpy.sif python driver.py

1. `adata = ad.read_h5ad(H5)`; assert `'neighbors' in adata.uns` and
   `'connectivities' in adata.obsp` — the re-embed MUST reuse the stored
   graph, never rebuild it.
2. `old = adata.obsm['X_umap'].copy()`; then
   `sc.tl.umap(adata, min_dist=0.5, spread=1.0)` (or agreed params).
   scanpy rewrites `uns['umap']` params automatically. Print old/new
   coordinate ranges and the params into the run log.
3. Render with the EXACT call shapes the pipeline used (modules/scanpy/bin/plot.py):
   - annotate UMAPs (matches plot_annotate loop):
     `fig, ax = plt.subplots(figsize=(10, 6))`;
     `plotter._umap(adata, col, ax=ax, legend_loc='right margin', legend_fontsize=9, legend_fontoutline=1)`;
     `plotter._save(f'annotate_umap_{col}')`
   - `cluster_umap_leiden`: figsize (8, 6), title `leiden Clusters`,
     `legend_loc='on data'`, `legend_fontsize=10`
   - `cluster_umap_sample_id`: figsize (8, 6), title `Samples`
     (default right-margin legend, fontsize 8)
   - marker panels: `plotter.plot_markers(adata, annotations, cluster_key='leiden', canonical_map=..., supplement_map=...)`
     with `annotations` = {cluster: {cell_type, key_markers}} from
     `annotation_report.tsv` final rows (never audit_report.json iteration
     snapshots), `canonical_map` = `table/audit_report.json['tissue_cell_types']`,
     `supplement_map` = `table/audit_report.json['marker_supplement']`.
4. Provenance + atomic write:
   `adata.obsm['X_umap_<old params>'] = old`;
   set `anndata.settings.allow_write_nullable_strings = True` first — scTE
   h5ad files carry nullable-string columns (raw/var `gene_barcode`) and
   `write_h5ad` raises RuntimeError without it;
   `adata.write_h5ad(H5 + '.tmp')`; `os.replace(tmp, H5)` — a failed run must
   leave the original h5ad untouched.
5. Generate into a scratch plot dir, back up the originals, then copy only the
   stale scope (table above) over the report. `plot_markers` rmtree's
   `<plot_dir>/marker/` before writing — never point it at the live dir.

## Memory

Peak RAM is the full h5ad plus `adata.raw.to_adata()` inside `plot_markers`.
Keep the whole driver in ONE process; if the host enforces a worker memory
cap, run the driver outside that cgroup (e.g.
`systemd-run --user --scope -p MemoryMax=8G apptainer exec ...`) instead of
splitting loads across processes.

## Verification before delivery

- Driver log shows expected file counts (4 root UMAP figures + 26 marker
  files) and sane sizes (>10 KB each).
- Visual check of `annotate_umap_cell_type.png`: legend entries unchanged,
  axes + numeric ticks on, no gridlines (user style), and the islands actually
  look tighter than before.
- If the artifact islands (see SKILL.md locus-artifact pitfall) still dominate
  the picture, the next lever is excluding the locus from HVG/PCA — a scope
  change that needs user confirmation, not a silent extra re-embed.

## Rollback is part of the recipe
An approved re-embed can still be reverted once the user sees the result
(Lung report 2026-12: user restored the min_dist=0.1 original after the
min_dist=0.5 re-render). Keep the original figures (byte-exact backup) and
the pre-embed coordinates (obsm backup key) so rollback is one copy + one
coordinate swap; restoring `uns['umap']` params is `find_ab_params(spread,
min_dist)` of the ORIGINAL params. Report the coverage/compactness numbers
with the proposal — a denser map is not automatically the preferred look.
