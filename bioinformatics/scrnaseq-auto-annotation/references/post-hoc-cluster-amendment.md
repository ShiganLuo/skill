# Post-hoc cluster amendment (absorbed-cell relabel)

Use when a cluster contains cells that belong to another population (kNN
merge-basin absorption — see SKILL.md) and the decision is to fix labels
rather than re-cluster. Amending is deterministic and preserves the run's
LLM annotations; re-clustering re-rolls LLM label quality and often
over-filters. Run everything inside scanpy.sif:
`apptainer exec --bind /data/16T /data/16T/Database/env/scanpy/scanpy.sif
python driver.py` — put long probes in a file (the terminal heredoc guard
rejects `&` and large binary paths).

Preferred implementation: the repo CLIs
`src/scRNAseq/scripts/python/utils/cluster_identity_adjudication.py
audit|adjudicate` (plus `knn_basin_sweep.py`, `h5ad_annot_io.py`) encode
steps 1-2 below — markers JSON, `--treat-as-one` supertype pooling, dry-run,
backup, `uns` provenance. Use them; the manual recipe below documents the
method when a case needs custom evidence.

## 1. Prove the mix numerically (identity in RAW gene space)

- `f['var']` is the HVG subset — measure on `raw/X` + `raw/var`.
- Two lobes: kmeans(2, random_state=0) on the suspect cluster's
  `obsm['X_umap']` → lobes; census cells within radius 1.0 of each centroid,
  grouped by cluster. Many blocks, or several suspect clusters at once:
  DBSCAN(eps≈0.7 UMAP units, min_samples≈10) per cluster instead — the main
  component is the core, every other component is a candidate block.
- Per lobe, mean log1p-CPM of: the claimed type's identity genes, the
  surrounding type(s)' identity genes, and structural genes. Foreign lobe =
  surrounding-type transcriptome (structural fraction ≈ that type's
  baseline) with claimed-type identity ≈ 0. Whole-block rule: own-type marker
  mean below 60% of the core's level = foreign (conservative — keeps true
  edge cells).
- Look-alike differential BEFORE declaring foreign: pericyte vs smooth
  muscle (Tagln shared, Myh11 negative → test Rgs5/Pdgfrb/Cspg4/Notch3) and
  myofibroblast vs FAP (Dpt/Col15a1/Col14a1). Only tight type-exclusive genes
  count as decisive; shared genes (Tagln/Acta2/Dcn/Aqp1/Klf2/Ppp1r12c) are
  physiological in both types and never settle a move.
- Rule out doublets (doublet_score distribution same as neighbors) and
  batch (per-lobe sample composition ≈ global).
- kNN edge composition (`obsp/connectivities` CSR): the foreign lobe holds
  mostly internal edges but its largest external share is the true cluster —
  that is what modularity merged on.

## 2. Reassign (never move coordinates)

- Back up the h5ad to scratch first.
- kmeans split; smaller lobe = candidates.
- Per candidate: majority `leiden` among kNN neighbors EXCLUDING all cells
  of the same cluster; fallback = UMAP-nearest other-cluster cell.
- Write `leiden`, `cell_type`, `llm_label` TOGETHER (the cluster→type report
  mapping must stay 1:1), recast columns to Categorical, set
  `anndata.settings.allow_write_nullable_strings = True`, then `write_h5ad`.
- Never edit UMAP coordinates — the figure is data, not layout.

## 3. Refresh every figure downstream of leiden

- `rank_genes_groups(groupby='leiden', method='wilcoxon', use_raw=True)`
  wrapped in `scRNAseq._swap_raw_for_deg(adata, True, set())` — needed only
  for the DEG-display figures; marker-panel genes are NOT recomputed.
- `ScanpyPlotter(plot_dir).plot_annotate(adata,
  annotation_keys=['cell_type','llm_label'], has_rank_genes=True)`,
  `.plot_cluster(adata)`, and `.plot_markers(adata, annotations,
  canonical_map=ctx['tissue_cell_types'],
  supplement_map=ctx['marker_supplement'])` with `ctx` = the run's
  `table/audit_report.json`; build `annotations` from the FINAL
  `annotation_report.tsv` rows (cluster → {cell_type, key_markers}) so panel
genes match the report's literature markers (PMIDs in `table/references.tsv`).
- `plot_markers` rmtree's `<plot_dir>/marker/` first: for a full refresh point
  at the real plot dir; for a single-type refresh use a scratch plot dir and
  copy back only that PNG.

## 4. Record and verify

- Append a `手动修订记录` section to `table/decision_log.md`: problem,
  measured evidence, operation (vote distribution per target cluster),
  figures refreshed, and the note that expression data and coordinates are
  untouched.
- Verify: readback of changed-cell counts (backup vs current), then vision
  the refreshed panel — focus cluster compact, zero stray points in foreign
  territory. Vision reads printed labels reliably but geometry only roughly;
  back geometry claims with the step-1 numeric census.
