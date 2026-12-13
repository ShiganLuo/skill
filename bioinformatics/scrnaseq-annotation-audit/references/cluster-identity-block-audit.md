# Cluster identity block audit (leiden vs UMAP geometry)

Symptom: one leiden cluster's cells split into disconnected UMAP blocks or sit
in another cluster's territory. Mechanism (kNN merge-basin): shared gene
programs lift mutual kNN edges above the modularity null, so leiden merges a
small population into a neighbouring community while UMAP — only an
approximation of local neighbourhoods — still places the cells elsewhere.
Cluster id and UMAP position are allowed to decouple; identity is decided by
transcriptome evidence, never by picture.

Canonical tools (Omics repo): `src/scRNAseq/scripts/python/utils/
cluster_identity_adjudication.py` (audit / adjudicate) with
`h5ad_annot_io.py`; `modules/scanpy/README.md` §2.1 is the user-facing 口径
doc this workflow must stay consistent with.

## Procedure

1. **Coordinate provenance first** (SKILL.md pitfall): establish which
   coordinate layer is authoritative and which earlier states exist; plan to
   audit pre-modification coordinates as well, outputs under distinct
   prefixes (`prewarp_`, `prepcdha_`, ...).
2. **Marker sets**: pool `audit_report.json` `iterations[-1].annotations`
   `key_markers` per cell_type (labels taken from h5ad obs per the standing
   rule). Dump the exact sets used to a JSON beside the results — the audit
   numbers are only reproducible with that list.
3. **Geometry per cluster** (own cells only): DBSCAN on UMAP coords,
   eps=0.7 / min_samples=10 (canonical tool defaults); core = largest
   component, other components = candidate blocks. Record block counts at
   eps 0.5 / 0.7 / 1.0 (sensitivity — a block that vanishes at eps 1.0 is a
   bridge-truncated split, weaker evidence), noise count, radius p50/p90,
   kmeans-2 sizes + centre separation.
4. **Per-block evidence** (three independent lines):
   - `own_ratio` = block mean / core mean of the own-type gene set's
     `mean_log` score on `raw` (log1p CP10k — never re-normalize). Within-set
     contrast only; cross-set argmax on `mean_log` is invalid because
     baseline abundance dominates.
   - Cross-set identity: `clipped_z` set scores at BLOCK level; report top1,
     top2, and especially `z_top1 - z_own`.
   - `outside-kNN votes`: per-cell majority cluster among non-own-cluster
     connectivities neighbours, aggregated over the block.
5. **Verdicts** — record every block, never silently drop:
   - FOREIGN = own_ratio < 0.6 AND top1 is non-own non-sister AND
     (z_top1 - z_own) >= 0.15 AND outside votes agree at sister level.
   - SPLIT_SAME_ID = own_ratio >= 0.6 AND no foreign call.
   - MIXED = everything else (weak-but-own, or ratio vs cross-set conflict)
     -> report for user decision, never conclude.
6. **Sister-type groups are per tissue** (endothelial subtypes, mural,
   lymphoid, myeloid; T subsets; epithelial progenitors). Configure them
   explicitly: without this, continua (arterial<->gCap, SMC<->pericyte) get
   falsely flagged as foreign.

Verdict-rule pitfalls (both cost a wrong verdict):

- The foreign margin is `z_top1 - z_own`, NOT `z_top1 - z_top2`; and vote
  agreement must accept sister-level matches. With strict equality a block
  whose votes and top1 disagree only at subtype level (monocyte vs
  macrophage) is demoted to MIXED despite three concordant lines.
- A high own_ratio does not clear a block when cross-set evidence is
  decisively foreign (ambient-bridge blocks: e.g. T cells carrying massive
  acinar ambient sit in the acinar territory while keeping T identity).
  Conflicting evidence is MIXED, not SPLIT_SAME_ID.

## Fix (adjudicate) — only after the user picks this option

Two routes per `modules/scanpy/README.md` §2.1: rescan k x resolution on the
stored `X_pca_harmony` for a purity plateau (re-clustering), or keep the
clustering and reassign confirmed foreign cells by outside-kNN majority.
Route 2, canonical tool, block threshold with per-cell moves:

```bash
apptainer exec --bind /data/16T /data/16T/Database/env/scanpy/scanpy.sif \
  python src/scRNAseq/scripts/python/utils/cluster_identity_adjudication.py \
  adjudicate -i <auto>.h5ad -m <markers>.json -s <clusters> -t 0.6 \
  -p modules/scanpy/bin/plot.py -d <reports>/plot
```

- Dry-run first (`-n`); compare the planned moves against the audit's
  block table before writing. `-s` limits scope to approved clusters.
- Moves are PER CELL: scattered noise cells and block-edge cells follow their
  own local majority, so one block can land mostly in one cluster with a few
  cells elsewhere. That is the rule's granularity, not a bug — record the
  full move breakdown and keep the dated backup as the rollback path.
- Post-write verification: readlink + target mtime (a symlinked h5ad writes
  THROUGH to its target; `shutil.copy2` backup keeps the SOURCE mtime, so its
  timestamp predates the run — that is not a failed write), cluster sizes
  match the plan, total cells unchanged, `uns["cluster_identity_adjudication"]`
  present.
- Record the move breakdown in decision_log regardless of tool-side logging;
  a log flag on a CLI is not evidence — confirm any claimed log file exists
  on disk, else write the facts into decision_log yourself.

When a batch applies BOTH relabels and deletions by row index, run relabels
first (row-preserving) and deletions second — deletion shifts every later row
index, so index lists computed before the write go stale silently. Batch tools
take an explicit index list and apply it verbatim, never a bare criterion-wide
run.

When the user's verdict DECREES a type (the block "is" Arterial etc.), do NOT
use kNN majority: boundary blocks vote for whatever surrounds them (a block
inside arterial territory can still vote gCap), contradicting the decree.
Move the whole block to the nearest cluster whose majority label is the
decreed type (nearest by block centroid), syncing leiden/cell_type/llm_label,
and record the decree in `uns` + decision_log as a manual verdict. Give every
fix a DISTINCT backup suffix (`.bak_<date>_<tag>`): the tool's `.bak_<date>`
name collides within one day and would overwrite the earlier fix's rollback
point.

## Fix option: deletion (删除)

When the user deletes a block (contamination removal, doublet removal), delete
exactly the decided set (non-noise DBSCAN components), then treat zone
cleanliness as a NEW finding to verify — DBSCAN components systematically miss
DBSCAN noise singles and same-type lobes that sit inside the core yet reach
into foreign territory, and those are visible on the figure just like the
block was.

- `ad = ad[keep].copy()` subsets obsp along obs dims. After the write, verify
  X, obsm, obsp/connectivities, obsp/distances and raw ALL carry the new n_obs
  and reconcile counts (before − per-cluster deleted = after). Any array still
  at the old count is a silent inconsistency.
- Distinct dated backup suffix, `uns` provenance (decision text, per-cluster
  deleted counts, eps/min_block). Key the provenance entry per RUN (e.g.
  `block_deletion_<date>_<n>`): a second same-day run writing the same `uns`
  key erases the first run's audit trail.
- Then the standard output refresh and a full block audit re-run under a new
  prefix: confirm the deleted blocks are gone AND no new separation appeared.
- Residue verification is data-level and centroid-relative: enumerate every
  cell whose NEAREST cluster centroid is not its own cluster (zone foreign
  cells) plus each cluster's cells far from its own centroid; classify each
  residue group with the per-gene evidence (fragment vs same-type) and either
  delete confirmed fragments or list the rest in the 待决策清单. Vision on
  the rendered UMAP cannot gate this — it reports "clean" while hundreds of
  residual points remain. Because centroids move with every deletion, a
  boundary single can re-qualify after the next write: expect small drift,
  do not chase boundary singles into infinite rounds — one cleanup pass,
  then list what remains.
- Zone definitions must enumerate the FULL sibling family of the territory
  owner — a "cells of type A inside type-B territory" sweep that lists only
  the nearest or largest B cluster leaves boundary strays of the un-listed B
  siblings alive, and they surface as the next "not deleted clean" report.
- Strays the user flags as isolated points ("no neighbours, blank around")
  get classified by a distance PAIR, never by eye: `d_own` = distance to the
  nearest same-cluster cell, `d_oth` = distance to the nearest other-cluster
  cell. `d_own > 1.0` = detached island — test its expression before touching,
  a genuine rare cell can embed oddly and look like debris; `d_oth < d_own`
  with `d_oth <= 0.5` = embedded in foreign territory; `d_own < d_oth` = a
  fringe tail of its own cluster and NOT an island. Fringe tails of
  display-warped groups scatter by construction, and flagging every fringe
  cell as  a stray over-marks the figure — mark only the classified targets.

Disposition per classified stray (evidence-gated, one row per cell):

| Evidence | Verdict | Action |
|---|---|---|
| Two lineage programs at core levels in the same cell; or top genes all mito/ribo/TE; or top genes all immediate-early (Fos/Egr1/Jun-type) with no lineage program; or tissue-contamination transcripts (e.g. muscle genes in lung) | fragment / stress shell / contaminant | delete — settled class, execute without re-asking |
| Label contradicts expression BUT expression matches the cluster the cell sits in (kNN majority) | mislabel | relabel to the kNN-majority cluster, syncing leiden/cell_type/llm_label — settled class |
| Label matches a coherent expression program, cell detached from its own group (d_own > 1.0) | displaced genuine single | USER decides — precedents conflict: a too-far single was ordered deleted, a displaced genuine GROUP kept |
| Intermixing of sister subtypes (fibroblast continua and the like) where the sitting cluster is a sibling type | heterotypic intermixing | keep — 真细胞不删 |

Junk classes are decided on the suspect cell's OWN top-N genes from raw plus
nnz/total counts against the population's percentiles — marker panels alone
miss shells: a droplet whose top genes are all mitochondrial, TE, ribosomal or
IEG reads "no markers" and poses as an unusual real cell. nnz at/below the
population p5 with any profile = low-content junk; healthy nnz with zero
lineage-panel signal = stress/contaminant shell. Gene names for top-gene
triage: `raw/var` is a dataframe whose `_index` attribute names a masked-string
GROUP (values + mask datasets) — there is no `raw/var_names` dataset; decode
`raw/var/<index_col>/values` and read rows from the CSR trio
(indptr/data/indices). The h5ad_annot_io GeneSpace helper exposes
`.values(gene)` only (no matrix/nnz accessors).
- When the user reports residuals the previous sweep missed, widen the scan
  definition (radius, family members, per-cell distance pairs) and answer
  with an exhaustive listing of the widened scan; recounting only the earlier
  narrow criterion reads as an insufficient scan.
- Visual cleanliness is not an evidence line. A large same-type lobe pulled
  toward a neighbour cluster by an ambient gradient (own program at core
  level, foreign program at ~2x ambient) is genuine cells; deleting it to
  tidy the picture destroys real cells. Keep it unless the user decrees
  deletion with that knowledge.
- Record the deletion (counts, before/after totals, backup name) in the audit
  README's 决议执行记录 section and the pipeline decision_log.md.

## Output refresh after a fix (only affected outputs)

Proven tail: `_swap_raw_for_deg(ad, True, set())` +
`sc.tl.rank_genes_groups(ad, "leiden", method="wilcoxon", use_raw=True)` +
restore raw + `ScanpyPlotter.plot_annotate(..., has_rank_genes=True)` +
`plot_cluster` + `plot_markers(annotations, canonical_map, supplement_map)`
(annotations / canonical_map / supplement_map from `audit_report.json`), then
write the h5ad so the recomputed DEG persists. This refreshes annotate_umap_*,
cluster_umap_*, rank_genes / DEG figures and marker panels in one pass.
annotation_report.tsv stays untouched when per-cluster annotations did not
change. Full-raw wilcoxon at ~40k cells runs well past 10 min — run it as a
background job with notify, and re-run the block audit afterwards to confirm
the fixed blocks are gone.

A label-column-only sync (no cell moves, e.g. llm_label catching up with an
already-decided cell_type) refreshes just that column's UMAP via
`plot_annotate(annotation_keys=[<col>], has_rank_genes=False)` — no DEG
recompute, no marker panels, one figure.

Some artifacts must be left stale on purpose: `plot/evidence/*` and
`table/*_signature.tsv` need the auto-run LLM's program gene sets, which are
not persisted anywhere — recomputing from substitute sets would overwrite
correct stored scores. Keep them at the old cell-set 口径 and state that in
decision_log in one line. Ship the refresh script into the TARGET output's
`scripts/` before launching its background run: a job started against a
script not yet copied fails at container start and the error surfaces minutes
later.

## Evidence collection for deferred blocks (补证据)

"补证据" means collect and report — no data change. Standard evidence =
mutually-exclusive marker panels (suspect type vs own type, plus a context
type when the block sits in a third group's territory), per-gene pct (raw>0
fraction) and mean (raw log1p CP10k) in THREE groups: the block, the own-cluster
core, the suspect-type core. Ship the panels as a JSON beside the tables and
the collector script under `scripts/`.

Decisive signatures:

- Misassignment: suspect-exclusive genes at pct ≈ 1.0 in the block with mean
  at or ABOVE the suspect core's own level, while own-type exclusive genes sit
  several-fold below the own core — the block IS the suspect type.
- Ambient bridge: own-exclusive genes at core level (identity intact) while
  suspect genes sit at the same low level as the own core (ambient baseline).
  If instead the suspect genes sit at the SUSPECT core's own level, the block
  is a composite/doublet, not an ambient bridge — calling it a bridge from set
  scores alone is exactly the misread this per-gene step exists to prevent.
- Doublet/composite: BOTH programs at core levels in the SAME cells (per-gene,
  never set level) is decisive BY ITSELF. `obs` doublet_score is a weak
  auxiliary only — fragment blocks routinely score at or BELOW the core and
  `predicted_doublet` may be all-zero when detection was never effective;
  never require it for the call.

Pitfalls (each invalidates a whole evidence table if missed):

- "≥1 gene detected" set hit-rates saturate under ambient RNA — every droplet
  in every group reads near 1.0 and the metric cannot discriminate anything.
  Judge at per-gene pct/mean only; keep set-level hit rates out of conclusions.
- Genes high in BOTH compared types (e.g. Fabp1/2 in enterocyte and acinar) are
  not mutually exclusive — drop them from the panel before judging.
- Group stats computed on a full-length per-cell array and averaged WITHOUT the
  group slice report the global mean for every group. Sanity gate: if all
  groups show identical values, the mask is missing; n_cells and doublet-score
  columns must already differ per group.
- Fragment/composite blocks appear in BOTH directions — type-A cells sitting
  in B's territory and type-B cells sitting in A's territory are usually the
  same phenomenon. Scan the partner direction's blocks with the same evidence
  before closing the case.
- Vision misreads scatter-plot cluster colours and invents point counts at
  small point sizes (adjacent palette blues/cyans are confusable). Ground
  every "what sits at location X" claim in data queries — leiden x cell_type
  cross-tab, nearest-neighbour distances, coordinate listings; use vision
  only to audit figure rendering.

## Deliverable shape

`<tissue>/cluster_identity_audit/` beside the h5ad:

- `README.md` — 口径 section (metric definitions, thresholds and their
  provenance, verdict rules, coordinate-state caveats, references), findings,
  then the 待决策清单.
- `cluster_geometry.tsv`, `block_audit.tsv`, `marker_sets_used.json`,
  `audit_summary.json`, `umap_block_overview.png`, pre-state copies.
- `scripts/` — the audit script and the output-refresh script.

Figure: grey background + numbered coloured markers for flagged blocks with a
one-line key under the axes — per-point "Cnn n=N" labels collide in dense
regions. Axes + ticks kept, no grid. The map exists so the USER can verify
your identifications (they will ask for it): number only the final classified
targets, never every suspect — over-marking the map is itself a defect.

When the user asks to verify identifications of cells ALREADY deleted, they
cannot be marked from the current h5ad: diff the oldest pre-deletion backup
against the current file by UMAP coordinates and plot the deleted cells'
original positions over the current background (crosses coloured by old type
or by class under review), pending candidates as numbered diamonds, key under
the axes. If backups are later deleted at the user's request, state in one line
that these maps lose reproducibility while the delivered PNGs remain valid. decision_log gets a dated entry: cause,
tool + flags, move breakdown, cluster sizes before/after, outputs refreshed,
what stayed deferred.

## 待决策清单 convention

When findings are deferred: one item per finding, 2-3 concrete options
((a)/(b)/(c)) plus one recommendation; when verdicts conflict, the option
that collects extra evidence (e.g. mutually-exclusive marker gene check)
comes first. No action until the user picks.
