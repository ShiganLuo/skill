# scRNA-seq mode_auto QC/Filter Architecture (modules/scanpy/bin/scRNAseq.py)

Reference for answering "why was cluster X removed / why does the summary say
whole_cluster" questions and for safely modifying the auto-mode QC loop.
Line numbers drift between edits — re-anchor by grepping the stable strings
listed below, not by trusting cached line numbers.

## Stable grep anchors

Note: mode_auto was refactored into `_auto_*` step helpers (one per numbered
Step: `_auto_cluster_iteration`, `_auto_annotate_all_clusters`,
`_auto_normalize_annotation_names`, `_auto_refine_annotations`,
`_auto_quality_reports`, `_auto_collect_merge_candidates`,
`_auto_handle_misannotated`, `_auto_upgrade_ambient_artifacts`,
`_auto_prepare_recluster_adata`, `_auto_finalize_outputs`). mode_auto itself
is orchestrator-only: iteration loop, resolution adjustments, continue/break,
snapshot bookkeeping.

- `misannotated_low_marker_overlap` — the flag set by the misannotated handler
  (now `_auto_handle_misannotated`)
- `filter_mode.*whole_cluster` / `"whole_cluster"` — filter-mode branches
- `def _check_cell_type_separation` — separation + over-clustering/misannotated classifier
- `def _analyze_cluster_quality` — per-cluster QC flags (low_genes/low_counts/high_mt)
- `def _filter_flagged_cells` — the actual cell/cluster removal
- `def _save_iteration_snapshot` — writes plot/iteration_NN/iteration_summary.txt
- `def _load_misannotated_flags` / `def _audit_annotations` — post-hoc audit
- `_NON_TE_TYPES` / `def _non_te_mask` — skip_te exclusion mask shared by the
  HVG filter and both DEG raw swaps
- `def _cc_gene_sets` / `def _regress_cell_cycle` — cell-cycle scoring +
  regression (auto mode, default OFF, see the section below)
- `def _canonicalize_cell_type_wording` — display-name rewrite of the Step 0
  tissue panel (see the panel-naming section below)

## Report files (per run, under `<output>_auto_reports/`)

| File | Holds | Trust |
| --- | --- | --- |
| `table/audit_report.json` | Machine-readable run history: `iterations[].flagged_clusters / quality_reports / misannotated / continuity_check / filter_n_removed`; run-level params | Ground truth for what the CODE did |
| `table/annotation_report.tsv` | Per-cluster final LLM annotation: cell_type, confidence, key_markers, flags, should_filter, is_subcluster, parent_cluster, should_merge, reasoning | Ground truth for what the LLM said |
| `table/annotation_audit.json` | Post-hoc independent verdicts (KEEP / DROP_ARTIFACT) per final cluster | Derived — DROP_ARTIFACT can be stale (see below) |
| `table/decision_log.md` | LLM-generated Chinese narrative of the whole run | Lowest — narrative can contradict code behavior; verify against audit_report.json |
| `plot/iteration_NN/iteration_summary.txt` | Per-round thresholds, flagged clusters + filter_mode, qc_table, cells_removed/remaining, outcome | Per-round truth |

`outcome` values: `clean`, `filter_then_repeat`, `no_cells_removed`,
`max_iterations`, `recluster_continuity`, `recluster_separation`.

Run-start hygiene: `mode_auto` empties `<output>_auto_reports/` (both
table/ and plot/, via `_clear_dir_contents`) before writing anything, so a
directory mixing iteration_NN snapshots from DIFFERENT runs (e.g. 3 snapshot
dirs but 2 `audit_report.json` iterations after a shorter rerun) can no
longer occur — if the counts disagree on current code, the audit lost an
iteration, see the FIXED note below.

## The whole-cluster deletion chain

Standing policy (user-set, enforced in code): **whole_cluster removal REQUIRES
a QC problem.** A QC-clean cluster is never dropped whole, no matter what the
separation heuristic or the LLM confidence says. Exactly two code paths assign
`filter_mode="whole_cluster"` (the `else` branch of `_auto_handle_misannotated`
and `_auto_upgrade_ambient_artifacts`); never add a third that skips the QC
gate.

1. **Step 3** `_analyze_cluster_quality`: per-cluster QC thresholds flag
   `low_genes`/`low_counts`/`high_mt` → `should_filter=True`,
   `filter_mode="cell"` (default).
2. **Step 3.75** `_check_cell_type_separation`: for each cell type with ≥2
   clusters, compute UMAP centroid pairwise distances. If max distance >
   `distance_threshold` (5.0): compare the clusters' LLM `key_markers` lists —
   average pairwise Jaccard **> 0.3 → "over_clustering"** (may suggest a lower
   resolution); **≤ 0.3 → "misannotated"** → flags the SMALLEST cluster of
   that type, regardless of its quality.
3. **mode_auto misannotated handler (`_auto_handle_misannotated`)**. Flow:
   (a) re-annotate the cluster IN PLACE via `_reannotate_cluster_in_place`
   with same-type peer markers injected as a prior-misannotation warning and
   the cluster's own old call hidden from other_annotations; label fixed →
   not flagged, adata.obs cell_type refreshed. (b) re-affirmed → the cluster
   is kept at CELL-level QC (`misannotated_low_marker_overlap` flag retained
   for audit) when it carries NO QC flag — the marker-overlap heuristic alone
   never removes a cluster. Only a cluster ALREADY flagged by cell-level QC
   is upgraded to `whole_cluster` (quality problem + separation + re-affirmed
   with low/medium confidence or unknown-style quality_flag); high confidence
   keeps it at cell level.
4. **Ambient-artifact upgrade (`_auto_upgrade_ambient_artifacts`)**: turns
   low-quality clusters that are ALSO spatially separated from same-type
   peers into whole-cluster removal (`ambient_artifact` flag) — gates on
   `ai_confidence` (low/medium only) plus `ai_quality_flag` (`low_quality`,
   or unknown/unannotated with low confidence); high-confidence low-quality
   clusters keep cell-level QC.
5. **Cross-iteration LLM feedback**: `_record_misannotation_events` appends
   each event (top_markers, peer_markers, confidence — NOT cluster ids, which
   are renumbered after re-clustering) to `misannotation_history`;
   `_match_prior_misannotation` re-matches clusters to that history by
   marker-set Jaccard (>= 0.25) on the next iteration and injects a
   "Prior annotation disagreements" warning block into the prompt. Every fix
   attempt lands in `iterations[].reannotation` in audit_report.json.
6. `_filter_flagged_cells`: `whole_cluster` drops every cell of the cluster
   with NO cell-level QC; `cell` mode applies min_genes/min_counts/max_pct_mt.

Resolution behavior across iterations: iteration 1 always respects the
user-requested resolution; later iterations may lower it on separation signals
(`suggested_resolution`) or raise it ×1.5 (cap 1.5) on spatial discontinuity.

## Known flaw + candidate fix

(FIXED) mode_auto's two re-cluster `continue` paths (resolution raise on
spatial discontinuity, resolution drop on cell-type separation) left
`iter_ctx` unappended, so a run taking those branches recorded FEWER
iterations in `audit_report.json` than `plot/iteration_NN/` snapshots
existed. Both `continue`s now append `iter_ctx` with outcome
`recluster_continuity` / `recluster_separation` first (anchor: `Record this
re-cluster round before`). Separately, reruns used to leave stale snapshots
from earlier runs on disk (the other way snapshot count and iteration count
disagreed) — fixed by the run-start clearing above.

(FIXED, twice) The misannotated path once deleted clusters unconditionally,
then still deleted QC-clean clusters on a medium-confidence re-affirm. Both
paths are gone: a re-affirmed QC-clean cluster stays at cell-level QC, and
whole_cluster is reachable only for clusters that already carry a QC flag.
Residual tuning watchpoint: the surviving upgrade chains still split on the
LLM's low/medium vs high confidence boundary — watch
`iterations[].reannotation` outcomes when tuning.

Also note: `_match_prior_misannotation` uses marker-set identity, so a cluster
whose DEG list shifts a lot after re-clustering may silently fail to match its
own history (Jaccard < 0.25) and get no warning — the remediation re-ask at
Step 3.75 still fires regardless, so the safety net holds.

## Recipe: "why was cluster X removed"

1. Find the round in `plot/iteration_NN/iteration_summary.txt`: the
   `flags=..., filter_mode=...` line identifies which branch fired.
2. Grep the flag string in scRNAseq.py to land on the handler.
3. Read `iterations[].misannotated` in audit_report.json for the numbers
   (cell_type, n_clusters, max_distance, marker_jaccard, flagged_cluster).
4. Cross-check annotation_report.tsv for that cluster's confidence and
   key_markers. QC-clean + whole_cluster removal is impossible on current
   code — a summary showing it comes from a run predating the policy change
   (or an old report left on disk). Cluster ids are RENUMBERED after each
   filtering round, so a cluster number in an iteration summary does not
   name the same cells in the final table or final h5ad: judge what is in
   the output by the final h5ad obs, never by a cluster number carried
   across artifacts.
5. Caveat: `_load_misannotated_flags` replays ALL historical misannotated and
   ambient flags into `_audit_annotations`, so a surviving cluster carrying a
   stale flag gets verdict DROP_ARTIFACT in annotation_audit.json. A stale
   flag is not evidence the cells are gone — check the final h5ad obs.

## Feature space: what the annotator's DEGs actually contain (skip_te)

`skip_te` filters at TWO points, each logged per iteration in
`log/group/scanpy/<tissue>/scanpy_auto_<flavor>.log`. The exclusion set is
`_NON_TE_TYPES = ["TE", "rRNA", "misc_RNA", "snRNA", "snoRNA"]`, shared by all
filter sites through `_non_te_mask(var_df)` (extend THAT constant to change
scope):

- `TE filter: ... removed` — before HVG selection (`_filter_te`, subsets the
  AnnData itself).
- `DEG: filtered TE/structural-RNA from raw (...)` — immediately before
  `rank_genes_groups`: `adata._raw` is swapped to the filtered copy and
  REVERTED right after the call. The mask is built from `adata.raw.var`, NOT
  `adata.var` (after HVG subsetting the latter holds only the ~3000 HVGs —
  indexing raw with it misaligns silently).

Consequences when auditing an annotation:

- The saved h5ad's `raw` holds the FULL matrix (filtered features restored),
  but `uns['rank_genes_groups']` was computed on the filtered raw — it is the
  annotator's true input. Read `rg['names'][cluster]` first; recomputing DEGs
  from the stored `adata.raw` verbatim answers a question the pipeline never
  asked and will disagree with the stored labels.
- Why structural RNAs are excluded: for low-RNA-content clusters (~1.3k
  genes/cell) the top-50 DEG list is otherwise dominated by rRNA
  (`LSU_rRNA_eukarya`), misc_RNA (`Metazoa_SRP`), MT genes and
  megabase-long protein-coding genes (AKAP9, SYNE2, MACF1, ANK2 — one
  captured fragment counts the gene as detected, so long genes skew
  positive exactly where content is lowest). The LLM then answers
  Unknown/low_quality even when the cluster is a genuine low-content
  subpopulation of an annotated lineage. MT genes stay IN (pct_mt QC
  handles pathology); structural RNAs stay OUT. Identity discrimination for
  residual cases: lineage-signature correlation + per-cell co-expression,
  recipe in the single-cell-data-intake skill's
  `references/h5ad-cluster-identity.md`.
- Regenerating the report plots after out-of-pipeline obs edits (manual
  relabel): rerun `plot_annotate` + `plot_markers` from the scanpy SIF
  against the edited h5ad — editing obs never touches existing PNGs. Plot
  workflow, container invocation, and the h5ad write-safety rules (import
  scRNAseq first for `allow_write_nullable_strings`, write to `.tmp` +
  `os.replace`, keep a `.bak`) live in that same recipe file.

## Maintenance rules for the skip_te filter

- User gene exclusion (`-E/--exclude-genes`, file of gene symbols):
  dropped from the CLUSTERING feature space only at the three `_filter_te`
  sites (`_filter_excluded`, right after `_filter_te`) — the genes stay in
  `raw` AND in the DEG space, so the annotator still sees e.g. MKI67 and
  can label "Proliferating X". `-D/--exclude-from-deg` (default OFF) also
  masks the list from the DEG raw swap (`_swap_raw_for_deg(adata, skip_te,
  exclude)` — the two swap sites were collapsed into this one helper, both
  call it and restore `adata._raw` from its return). Scope split rationale:
  masking cycle genes from DEG blindfolds the LLM — the no-cc ovaries run
  (2026-11) then labeled a chimeric cycling cluster "Secondary oocyte" off
  the 24 true oocytes' NLRP genes because it could not see the cycling
  evidence. Wiring: `Params.scanpy.<counter>.auto.exclude_genes` (path) +
  `exclude_from_deg` (bool) — four config surfaces. `_cc_gene_sets(adata)`
  returns a TUPLE of gene lists (not a dict) — iterate generically. Known
  limit: excluding the Tirosh cycle genes does NOT break up cycling-cell
  chimeras (shared histone/replication program survives and dominates the
  kNN); the validated fix is cycle-excluded SUB-clustering per chimera
  before annotation, not global graph tweaks (full cycle regression
  over-corrects on this dataset — one-UMAP-mass signature).

- Structural-RNA exclusion lives in module-level `_NON_TE_TYPES` +
  `_non_te_mask(var_df)` in scRNAseq.py, shared by the HVG-time `_filter_te`
  and BOTH DEG-time raw swaps. Never inline a local
  `~var["gene_type"].isin([...])` at a new call site — reuse the helper or
  the scopes drift apart silently. To change scope, edit `_NON_TE_TYPES`
  only, and update the `-x/--skip-te` help text plus the two log lines in
  the same commit so log-grepping stays reliable.
- The DEG-time mask MUST be built from `adata.raw.var`, never
  `adata.var` — after HVG subsetting `adata.var` holds only the ~3000 HVGs
  and indexing the 19k-gene raw with it misaligns (or truncates) silently.
- The user pushes ALL Omics changes to `origin/main` at the end of a task
  (see the skill's Pitfalls for the push procedure).
- Match reply weight to edit size: when the diagnosis is done and the fix is
  a few lines, deliver the anchors + replacement in one message — long
  deliberation or repeated exploration over an obvious edit makes this user
  take the task over. Answer "why not X" questions with the mechanism
  (object lifetime, aliasing, filter semantics), not another exploration
  pass. Reserve multi-step investigation for problems that actually need it.

## Pitfalls

- iteration_summary.txt can list the SAME cluster twice (base QC report row +
  appended misannotated report row) — duplicate row, not two clusters.
- `cells_removed` > sum of flagged cluster sizes is normal: whole-cluster
  removal stacks with cell-level QC applied across all flagged clusters.
- A last-round mismatch between flagged cluster size and `cells_removed`
  (outcome=max_iterations) has occurred and is not fully explained — before
  claiming the cluster is or isn't in the output, verify against the final
  h5ad's obs, not the summaries. Per-round annotated h5ad can be kept for this
  via the save_iteration_h5ad option (off by default).

## Rerun artifact hygiene: `plot_markers` never cleans up

`plot_markers()` (plot.py, anchor `marker_dir = os.path.join(self.plot_dir,
"marker")`) only `makedirs(exist_ok=True)` and ADDS one PNG per current-run
cell_type (`{safe_ct}.png` where `safe_ct = ct.replace("/", "_").replace(" ",
"_")`). It never deletes previous-run files, and mode_auto reruns (snakemake
`--forcerun scRNAseq_scanpy_auto`) write into the SAME
`<output>_auto_reports/plot/marker/` directory. When the cell_type LABELS
change between runs (LLM-dependent naming: `_query_tissue_cell_types` builds
the canonical set dynamically each run; `_auto_normalize_annotation_names`
maps onto it — singular vs plural style flips run to run), old files don't
get overwritten, they ACCUMULATE under the new names: one directory holding
two generations of plots, only one of which matches the final h5ad.

- Diagnosing "duplicate-looking" marker plots: group files by mtime (each
  run's batch is seconds apart), diff the name sets against the CURRENT
  `table/annotation_audit.json` `findings[].current_cell_type` — files not in
  that set are orphans from an earlier run whose h5ad has been overwritten.
- Same failure mode applies to every plot function that names outputs from
  annotation content (`plot_annotate` etc.) and to the cellranger twin
  reports; check both `*_auto_reports` dirs.
- (FIXED) `plot_markers` now `shutil.rmtree`s the marker dir before
  rewriting, so reruns no longer accumulate orphan PNGs.
- (FIXED) mode_auto now clears the whole `<output>_auto_reports/` tree at run
  start (`_clear_dir_contents`), which also covers the cellranger twin
  reports and every plot function that never cleaned up.
- `plot_markers` sanitizes filenames (`safe_ct = ct.replace("/", "_").replace(
  " ", "_")`), so display labels containing spaces never reach the filesystem —
  `Myometrial smooth muscle cell` writes `Myometrial_smooth_muscle_cell.png`.

## Marker plot gene source: canonical over key_markers

`plot_markers` panels must show the cell type's CANONICAL literature
markers (the LLM tissue panel `tissue_cell_types`, or the annotation's
`canonical_markers`), NOT `key_markers` — the user corrected this
explicitly. `key_markers` are per-cluster evidence genes picked from the
DEG/specificity table (generic ECM genes dominate for stromal types,
stain everywhere via ambient spill, and a label shared by N clusters
unions N×10 panels into an unreadable grid). Source priority inside
`plot_markers(…, canonical_map=…)`: `canonical_map[cell_type]` → the
annotations' `canonical_markers` → `key_markers` union as last resort;
the figure title suffix records which source was used (`— canonical
markers` / `— key markers (DEG)`). The panel is loaded from
`audit_report.json`'s `tissue_cell_types` (reannotate path) or `ctx`
(auto path) — grep `canonical_map` for the wiring. NEVER fill
`canonical_markers` from the cluster's own DEGs and render them as a
signature panel — generic genes stain everywhere and the panel proves
nothing; the user will call it immediately.

Supplement for confusable types (`-X/--marker-supplement`): when sibling
types' canonical panels overlap (myofibroblast / smooth muscle / stromal
fibroblast all read as ACTA2+TAGLN+ECM), a per-tissue supplement JSON
`{cell_type: {positive: [...], negative: [...]}}` appends discriminating
combination markers to the marker panels — negatives get an `(exp. absent)`
title suffix and serve as contrast against the sibling types. Wiring:
`Params.scanpy.<counter>.auto.marker_supplement = {tissue: path}` (four
config surfaces like cluster_annotations; smk passes `-X` in scanpy_auto
and scanpy_reannotate). Auto mode ALSO generates an LLM-produced
supplement by default: one extra LLM call after the annotation loop
converges (`_generate_marker_supplement`, same graceful-degradation
pattern as the panel-name canonicalizer) writes
`table/marker_supplement.auto.json`; both paths merge per cell-type key
with the human `-X` entries winning, and `marker_supplement_llm: false`
(CLI `-M`) disables it. DISPLAY-ONLY: never merged into the tissue panel,
LLM prompts, or specificity scoring — do not silently change annotation
behavior with it. Cell-type keys match case-insensitively (LLM labels drift
run to run); genes missing from the matrix are logged and skipped; `_`
keys are comments. Cheapest panel-refresh loop: a NO-OP override entry
(corrected == original) plus `--forcerun scRNAseq_scanpy_reannotate
--rerun-triggers mtime` — mode_reannotate's `in_place and not labels_changed`
branch is a figure-only rerun (plots + reports regenerate, h5ad untouched,
no .bak). plot_markers also warns on canonical/supplement genes absent from
var_names instead of silently dropping them.

## Evidence-type rendering: position + negative evidence (plot_evidence)

Some corrections rest on evidence a UMAP feature panel cannot carry — a
compartment-level call (e.g. myometrial vs endometrial fibroblast) whose
support is UMAP location + ABSENCE of the other compartment's identity
markers + weak relative enrichment (all specificity folds < 1.5x, no
diagnostic canonical set exists). Absolute per-gene colour scales hide
relative enrichment (other compartments' absolute signal dominates) and
negative controls render as "empty" panels. Render `plot_evidence`
instead — one figure per corrected cell type:

- cluster×gene dotplot (`sc.pl.dotplot(..., standard_scale="var")`): rows =
  genes grouped `negative controls (expected ABSENT)` first, then
  `positive (relative enrichment)`; columns = EVERY cluster; colour = mean
  scaled per-gene row (a row reads as a cross-cluster comparison), dot size
  = pct expressing. The claim is directly decodable: target column small/
  light on the negative rows, big/dark on the positive rows.
- `table/<Cell_Type>_evidence.tsv`: per-cluster `mean_expr`/`pct_expr` per
  gene (columns gene, role, cluster, n_cells) — the numbers ARE the claim;
  the figure is only their shape. Graded ambient signal (a negative marker
  present at low level) reads honestly in the table instead of being
  flattened to "absent".
- Gene roles come from the override JSON's `evidence_markers` `{negative:
  [...], positive: [...]}`; `mode_reannotate` routes it via `evidence_map`
  and excludes those cell types from `plot_markers` (grep `plot_evidence` /
  `evidence_map` for the wiring). Plot code lives in plot.py which imports
  `csv`, NOT pandas — write tables with `csv.DictWriter`.

## Annotation granularity: subtype calls need subtype evidence

LLM annotations over-resolve granularity — a lineage-level population gets
a subtype name whenever 1–2 subtype genes appear anywhere in the DEG list,
even below the 2.0x specificity threshold. Audit every subtype call
(venous/arterial endothelium, progenitor, sub-lineage) against three
artifacts before accepting it:

1. `table/annotation_report.tsv` — the confidence plus the specificity
   folds quoted in `reasoning`. A subtype call at medium confidence whose
   subtype markers all sit under the 2.0x threshold is a lineage-level
   call wearing a subtype name.
2. `table/annotation_audit.json` — `findings[].top_degs` and
   `neighbour_jaccard`. Subtype genes ABSENT from the audit's top DEGs mean
   the subtype call rests on genes the independent audit never ranked;
   combined with high top-DEG overlap against a sibling cluster of the same
   lineage, the two clusters are halves of ONE population split along a
   biological gradient (arterio-venous, stromal maturity), not two types.
3. The marker UMAP (`plot/marker/<Cell_Type>.png`) — subtype genes must
   concentrate in THAT cluster alone; broad same-lineage staining supports
   collapsing to the lineage name.

Decision rule: keep the subtype only when ≥2–3 subtype-specific markers
are TOP-ranked with high folds AND confidence is high; otherwise collapse
to the lineage name. Mixed granularity within a lineage is the CORRECT
end state (one sibling keeping a hard-won subtype, the other collapsed) —
align granularity to evidence per cluster, not across the lineage.

State labels are not identities (user doctrine): a bare state name
(`Proliferating cell`) is never an acceptable annotation — cycling cells
carry their lineage (`Proliferating glandular epithelial cell`) or fold
into the lineage name. And a state label sitting in TWO disconnected UMAP
patches is a chimeric cluster: the state program (cycling genes dominate
kNN) merged two lineages into one leiden cluster. Split and name each part
per the intake recipe's chimeric-cluster section; the cluster-keyed
override cannot express two labels in one cluster.
When the user asks which annotations to change, present the COMPLETE
change table first — every cluster → current label → proposed label →
evidence → keep/change status, INCLUDING the clusters checked and kept
with the reason — then wait for the naming decisions before executing;
compartment-level vs subtype-level naming is the user's call.
Correction is display work, not analysis — NEVER rerun auto for a rename
(hours of re-cluster + LLM, and leiden ids are renumbered across
iterations, so an id-keyed override can land on a different population
after the rerun). The pipeline-native fix is the `scanpy_reannotate`
rule: a per-tissue override JSON under
`Params.scanpy.<counter>.auto.cluster_annotations` overwrites the auto
h5ad IN PLACE (`.bak` keeps one generation) and regenerates the reports —
see the override section below. For one-off manual relabeling outside the
pipeline, the recipe in the single-cell-data-intake skill's
`references/h5ad-cluster-identity.md` still applies, as does annotate-mode
`-C/--cluster-annotations` (`-C` exists ONLY on the annotate subcommand);
`_audit_annotations` auto-emits `table/cluster_annotations_draft.json`
for RENAME/DROP_ARTIFACT verdicts as the starting point.

## Auditing a delivered h5ad without containers (host h5py)

To answer "which leiden id carries cell type X" on a multi-GB delivered
h5ad, read the two categorical obs columns directly with h5py from the
host python — no scanpy container, no full AnnData load, seconds instead
of minutes:

```python
def read_cat(g, name):
    d = g[name]
    codes = d["codes"][:]
    cats = [c.decode() for c in d["categories"][:]]
    return np.array(cats, dtype=object)[codes]

with h5py.File(path, "r") as f:
    leiden = read_cat(f["obs"], "leiden")
    ct = read_cat(f["obs"], "cell_type")
```

This is the ground truth for override-JSON cluster ids (iteration
snapshots renumber; the final h5ad does not).

## Cluster-annotation overrides: scanpy_reannotate (in-place)

The pipeline-native correction path for a wrong or too-fine cluster label
on a delivered auto output. Architecture:

- **Override JSON** (one per tissue/counter), schema identical to
  annotate-mode `-C`: `{"<leiden_id>": {original_cell_type,
  corrected_cell_type, [canonical_markers], [evidence_markers
  {negative: [...], positive: [...]}], reasoning}}`; ids are strings
  and must exist in the FINAL auto h5ad's leiden. Optional
  `canonical_markers` supplies literature markers for a corrected label
  missing from the tissue panel and feeds that label's marker plot.
  Per-TISSUE mapping, never one global
  JSON: both tissues of a counter carry clusters 0..N and a shared JSON
  would silently relabel the wrong tissue.
- **Config**: `Params.scanpy.<counter>.auto.cluster_annotations` maps
  tissue name -> JSON path; four config surfaces as usual (workflow json
  + schema, module json + schema).
- **Rule** `scanpy_reannotate`: input = auto h5ad + JSON; declared
  `output:` is a MARKER file `<auto>.h5ad.reannotated` (one timestamp
  line, DAG ordering only — snakemake allows exactly one producer rule
  per file, so a rule that rewrites the auto h5ad in place cannot also
  declare it).
- **reannotate subcommand** (scRNAseq.py): applies
  `_apply_cluster_overrides` (audit trail in
  `uns["cluster_annotation_overrides"]`; fails LOUDLY when an entry's
  `original_cell_type` does not match the cluster's current label —
  leiden renumbering would otherwise let an id-keyed override corrupt the
  wrong cluster silently; an already-corrected label passes, keeping
  re-application idempotent), then rebuilds the report from the AUTO
  run's authoritative annotation store
  `audit_report.json` → `iterations[-1].annotations` (confidence,
  (confidence, key_markers, FULL reasoning — the report TSV's `reasoning`
  column is truncated to 200 chars and cannot answer "how did the LLM
  annotate this" on its own), with the annotation_report.tsv as
  fallback only — rebuilding from partial TSV columns silently drops the
  LLM reasoning, and the report must never lose the evidence trail;
  untouched clusters keep their original reasoning verbatim, overridden
  ones carry the JSON's. Regenerates annotation_report.tsv +
  annotation_audit.json + marker plots + the cell_type UMAP inside the
  auto run's own `_reports/` dir, backs the auto h5ad up to `.bak` and
  atomically replaces it (tmp + os.replace). The backup is written ONCE (only when `.bak` does not yet exist) — later re-annotation
  passes must never clobber it, it is the only copy of the original
  labels. No parallel `_reannotated` artifact set survives —
  the user rejects duplicate artifact trees; in-place with `.bak` is the
  requested shape.
- **Ordering guard**: `scanpy_advanced` and `scanpy_pseudobulk` take the
  marker as a CONDITIONAL input (`[]` when the tissue/counter has no
  override configured), so consumers always read post-override labels —
  without it a scheduled consumer could read the h5ad before the rewrite
  lands.
- **node.py** registers the marker only for tissues present in
  cluster_annotations.
- **Cluster-keyed limitation**: one override entry = one label per leiden
  cluster (the rebuild reads a single `cell_type` per cluster). A cluster
  carrying two identities (chimeric state-merged cluster) needs the per-cell
  relabel in the intake recipe — and any LATER reannotate pass collapses
  such mixed labels back to one, so re-verify split labels after every
  reannotate run.
- **Categorical ghost labels after any obs relabel**: `obs["cell_type"]`
  is Categorical; rewriting values leaves the OLD label in
  `.cat.categories` with 0 cells, and scanpy draws a legend entry for
  EVERY category — the stale name keeps showing in regenerated UMAP
  legends even though obs values are correct (verify via
  `(col == c).sum() == 0`, not via the value counts). After applying
  overrides, `remove_unused_categories()` and realign
  `uns["cell_type_colors"]` (palette is POSITIONAL to categories: map
  old→new by category NAME, or delete the key and let scanpy rebuild).
  `_apply_cluster_overrides` does both — keep it that way at every call
  site. h5py-based obs reads show the same ghost as a categories entry
  with no matching codes.
- Editing the JSON re-triggers only reannotate (the JSON is a rule
  input). To RE-RUN just the fixup after a code edit, target the marker
  with `--forcerun scRNAseq_scanpy_reannotate --rerun-triggers mtime`: the
  default triggers include `code`, so touching the rule/script re-queues
  the whole upstream chain (cellranger count onward) and a 2-minute
  relabel silently becomes a full pipeline rerun. A LATER full auto rerun
  (upstream change) rebuilds the h5ad
  from scratch and re-empties the reports — reannotate then runs again
  downstream, but the JSON's cluster ids must be re-verified against the
  NEW leiden before trusting them.

Dry-run probe gotcha: node.py registers auto-and-downstream targets only
when LLM_METHOD / LLM_MODEL / LLM_API_KEY / LLM_BASE_URL are ALL set in
the probe shell — without them the DAG silently truncates at
scanpy_merge and the probe proves nothing about downstream wiring.
Export placeholder values for the probe (they never reach the LLM under
--dry-run).

## Cell-cycle regression (default OFF — user-set)

Cycling subpopulations (MKI67/TOP2A-high) cluster by proliferation phase
instead of lineage identity — a cycling glandular cluster draws a thin tail
across the luminal compartment, and small cycling clusters look "scattered"
on UMAP. mode_auto therefore scores and regresses cell-cycle state before
dimensionality reduction:

- `_cc_gene_sets(adata)`: curated Tirosh-style S/G2M gene sets intersected
  with the panel. `_regress_cell_cycle(adata, enabled)`: scores S/G2M on the
  log-normalized FULL-gene matrix, writes `S_score`/`G2M_score`/`phase` to
  obs (audit trail), then `sc.pp.regress_out` + re-scale.
- Hook point: inside `_auto_cluster_iteration`, after normalize_total+log1p
  and BEFORE `_filter_te`/HVG subsetting — regressing the HVG-subset or
  already-scaled matrix is invalid.
- Default OFF (user-set): config `Params.scanpy.<counter>.auto.regress_cell_cycle:
  false` (both counters), CLI `-C/--no-regress-cell-cycle` also disables; the
  smk emits `-C` when the config is false. Regression was turned OFF after it
  collapsed cluster structure on real data (signature below); the code path
  stays, failure-safe: on any error the pre-regression matrix is restored and
  clustering continues unregressed with a warning.
- Collapse signature (why it is OFF): with regression ON, every annotated
  cell type can intermix into ONE UMAP mass with only immune cells separating
  — `regress_out` removes the cell-cycle axis that co-varies with lineage
  state and flattens the embedding. When a run shows a one-blob UMAP, flip
  the config off and re-cluster before suspecting the annotation.
- Delivered h5ads are NOT retroactively changed — the tail disappears only
  on a rerun (`--forcerun scRNAseq_scanpy_auto`). When auditing an old file,
  a cycling cluster smeared across its lineage compartment is the expected
  pre-regression signature, not an annotation error: one leiden cluster,
  high cycling-gene score, tight kNN in the main blob plus a thin tail of
  early-phase cells sitting near the compartment of origin.

## Cell-type panel naming: canonicalization + manual fixes

The Step 0 tissue panel (`_query_tissue_cell_types`) is LLM-generated every
run and mixes naming styles ("Endothelial_Cell_Arterial", "Macrophage",
"Perivascular_Cell_Pericyte"), and those keys land verbatim in
`adata.obs["cell_type"]` and every legend. Two layers handle it:

- `_canonicalize_cell_type_wording` (right after the panel query, ONE extra
  LLM call) rewrites panel keys into conventional English word order —
  modifiers first, head noun last, spaces, subtype qualifiers kept. Purely
  cosmetic: marker lists carried over unchanged (merged when two old names
  collapse), reserved names (Unknown/Unannotated/Unverified_TE/ERVK_high/
  Alu_high) pass through, and any LLM/parse failure keeps the original panel.
  Panel keys remain LLM-dependent run to run.
- LLM naming can still be biologically sloppy: a panel key like
  `Perivascular_Smooth_Muscle_Cell_Pericyte` reads as two cell types. Judge
  by the markers (RGS5/KCNJ8/PDGFRB decisive -> pericyte; MYH11/DES high ->
  smooth muscle) and fix the delivered h5ads with the manual-relabel recipe
  in the single-cell-data-intake skill's `references/h5ad-cluster-identity.md`
  rather than rerunning — a rename is display work, not analysis.

## Output h5ad data contract (which file holds full-gene raw counts)

The qc→merge→auto chain produces three artifacts with three DIFFERENT count
layouts — pick the source by what the downstream needs, not by proximity in
the chain:

| Artifact | `X` | `layers["counts"]` | `.raw` |
| --- | --- | --- | --- |
| `{sample}_{counter}_qc.h5ad` | raw integer counts | — | — |
| `{tissue}_{counter}_merged.h5ad` | raw integer counts | FULL-gene integer (`X.copy()` before any normalization) | — |
| `{tissue}_{counter}_auto.h5ad` | scaled HVG subset | HVG-SUBSET integer (~n_top_genes features) | full-gene but log1p(CP10K) |

Why the auto file is doubly unusable for counts: the entry stash
`if "counts" not in adata.layers: adata.layers["counts"] = X.copy()`
(anchor: `Save raw counts for re-clustering`) exists for the INTERNAL
re-cluster loop (`_auto_prepare_recluster_adata` restores from it), but
`_auto_cluster_iteration` ends with `adata = adata[:,
adata.var["highly_variable"]].copy()` (HVG subset), and an AnnData gene
subset slices `layers` along with `X`; `.raw` is assigned right after
normalize_total+log1p (anchor: `adata.raw = adata.copy()` inside
`_auto_cluster_iteration`), so it holds normalized values, never integers.
Nothing in the auto h5ad carries full-gene integer counts.

Consequence for count-based downstream (pseudobulk/PyDESeq2, any DESeq2-style
aggregation): consume TWO files — the auto h5ad for obs annotations
(`cell_type`, `sample_id`, `leiden`) plus the merged h5ad for full-gene
integer counts. `modules/scanpy/bin/pseudobulk.py` ships this as
`--h5ad <tissue>=<auto.h5ad> --counts-h5ad <tissue>=<merged.h5ad>`; the
`scanpy_pseudobulk` rule wires exactly this pair (`input.h5ad` = the auto
file, `input.counts` = the merged file, both flags emitted);
`prepare_counts` re-joins by obs_names and VALIDATES that every annotated
cell exists in the merged file (auto QC only drops cells, never adds, so the
subset direction is always safe; anchor: `counts source:` log line).
Never collapse the wiring to the auto file alone: the single-file path
finds the HVG-subset counts layer, fails the shape check against full-gene
`.raw`, silently falls back to summing the log1p matrix — wrong data fed to
DESeq2, wrong gene count, discovered only at real-data time. When
annotation overrides are configured for the tissue, pb additionally
takes the `<auto>.h5ad.reannotated` marker as a conditional input (see
the override section) so it groups cells by the corrected labels.

Pseudobulk compare scoping and the report output (change BOTH sides
together): `Params.scanpy.<counter>.pseudobulk.compare` entries are
tissue-scoped strings (`tissue:ref:treat[=label]`) from ONE shared list,
while each `scanpy_pseudobulk` job defines only its own tissue via
`--h5ad` — pseudobulk.py rejects a compare whose tissue is not defined,
so the run block filters entries by `wildcards.tissue` prefix (raising
with the config key when the scope has none) and node.py gates per-tissue
registration with the SAME prefix filter. The declared output
`pseudobulk_report.html` is written by pseudobulk.py ITSELF
(`_write_html_report`, unconditionally at the end of `main()` — it walks
the output tree, so zero-result and skip-flag runs emit it too); keep the
writer in the script — a declared output with no producer fails the job
after full success. Because the counts-h5ad path rebuilds the AnnData
WITHOUT `.raw` (verified integer counts in X), the QC/heatmap readers
(`pca_exploration_plot`, `sample_filter_plot`, the DEG heatmap) take
raw-or-X fallbacks like `aggregate_pseudobulk` — preserve that pattern in
any new reader.

Stable grep anchors for this contract: `--counts-h5ad`, `counts source:`,
`_resolve_count_matrix`, `Save raw counts for re-clustering`,
`Restoring raw counts + full gene set` (the iteration>1 restore).

Maintenance rule: any NEW step between merge and auto that subsets genes
(`[:, mask].copy()`, HVG, TE filter) or reassigns `.raw` changes this table
— re-verify the contract (and the pseudobulk wiring) in the same change,
not when a real run produces nonsense DEGs. Also: `adata.raw` is a Raw
VIEW — it has no `.obs` and no layers; plotting/report code takes labels
from `adata.obs` and expression from `adata.raw[:, genes].X`
(`raw.obs` dies with AttributeError).
