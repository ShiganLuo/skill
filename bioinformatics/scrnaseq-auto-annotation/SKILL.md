---
name: scrnaseq-auto-annotation
description: Use when running scRNAseq.py auto mode for LLM annotation.
tags: [bioinformatics, scrnaseq, annotation, llm, single-cell]
version: "2.0"
author: hermes
license: MIT
metadata:
  hermes:
    tags: [bioinformatics, scrnaseq, annotation, llm, single-cell]
    related_skills: [snakemake-module-config, omics-script-engineering]
---

# scRNAseq Auto Mode Annotation

## When to Use
- Running `scRNAseq.py auto` (subcommand form; `-i/-o/-p` plus `-x -S <genome> -T <tissue>`) for automated cell type annotation
- Improving annotation accuracy with species-specific markers
- Adding new parameters to the scanpy Snakemake module
- Debugging LLM-based annotation workflows

## Purpose
Automated cell type annotation for single-cell RNA-seq data using LLM + PubMed verification.
No manual marker dictionaries required — fully automated. **GENERAL-PURPOSE** — no tissue-specific hardcoding.

## Architecture

**Currently deployed**: commit `bed1b16` (simple LLM-annotation loop + species + skip_te).
**Latest code on main**: v14 orchestrator design (not in use — user reverted).

**Why `bed1b16` over `f6d3415`**: `f6d3415` lacks `--species` and `--skip-te`.
Without species, LLM gives generic annotations (no tissue-specific types like
Theca_cell, Ovarian_surface_epithelium). Without skip_te, TE genes dominate
DEG → Alu_high clusters, 429 rate limiting cascades Unknowns.

Simple loop (`bed1b16`):
```
Step 0: Query tissue-specific cell types from LLM (species-aware, once per run)
while iteration < max_iterations:
    Step 1: Cluster (Leiden, harmony batch correction)
    Step 2: AI annotate each cluster (LLM primary)
    Step 3: Quality analysis (QC + separation + continuity)
    Step 4: Filter flagged clusters or finish
```

v14 orchestrator (on main, not deployed):
- Program = sensor + executor (clustering, annotation, QC, state collection)
- LLM = sole decision-maker (sees complete state, picks action)
- PMID gate = constraint that exposes LLM hallucinations

```
Step 0: Query tissue-specific cell types from LLM (species-aware, once per run)
    ⚠️ CRITICAL DEPENDENCY: if this returns empty, ALL downstream scoring = 0
    📦 Cached to {output_dir}/tissue_markers_{query}.json for cross-run stability
Step 0.5: Verify tissue markers against PubMed (sample 3 per type)
    ↓
while round < max_recluster_rounds:
    Step 1: Cluster (Leiden, harmony batch correction)
    Step 2: AI annotate (program score → LLM disambiguate → PMID gate)
    Step 2.5: Resolve Unknown clusters against tissue reference (score>1.5, ≥3 matched)
    Sensors: QC + separation + boundary sharpness + continuity + spatial mismatch
    CP: SINGLE orchestrator checkpoint → accept / correct / filter / adjust_resolution
        + auto-correct safety net for over-clustered types
```

See `references/architecture-evolution.md` for v3→v14 history.

## Key Parameters

| Param | Default | Notes |
|-------|---------|-------|
| `--resolution` | 1.0 | Leiden resolution (scanpy default). NO recommended range — adjust per biological context. |
| `--n-pcs` | 50 | PCA components (ignored when auto_n_pcs=True) |
| `--auto-n-pcs` | True | Auto-detect n_pcs via relative change + stability (v2, fixed 2026-09-15). Use `--no-auto-n-pcs` to disable. |
| `--n-neighbors` | 50 | k-NN neighbors |
| `--n-top-genes` | 3000 | HVGs |
| `--batch-method` | harmony | harmony/bbknn/"" |
| `--skip-te` | False | Exclude TE from DEG |
| `--species` | (none) | Genome build for species mapping (e.g. Mmul_10, GRCh38, GRCm39) |
| `--max-iterations` | 3 | Hard ceiling on QC loops (bed1b16 uses `--max-iterations`, main uses `--max-recluster-rounds`) |
| `--min-genes` | 200 | QC: min genes per cell |
| `--min-counts` | 3000 | QC: min UMI per cell |
| `--max-pct-mt` | 20 | QC: max MT% |
| `--llm-method` | (required) | openai/anthropic/ollama |
| `--llm-model` | (required) | Model identifier (empty → `gpt-4o` fallback cascade) |
| `--llm-base-url` | (required) | API endpoint |
| `--llm-api-key` | (required) | API key |

Argparse defaults DO fall back to `LLM_*` env vars (so env-only replay
works), but expand all four from the `.bashrc` `LLM()` function and pass them
explicitly — see the LLM-config pitfall.

## Species Mapping

```python
species_map = {"Mmul_10": "macaque (Macaca mulatta)", "GRCh38": "human", "GRCm39": "mouse"}
```

Passed as `--species Mmul_10` → LLM gets "macaque (Macaca mulatta) ovaries".

## Annotation Flow (per cluster)

1. Fetch top 50 DEG from `rank_genes_groups`
2. Program scores against tissue_cell_types (specificity-weighted)
3. Three regimes:
   - score ≥ 1.5 + margin ≥ 0.3 → program decides, PMID pre-check
   - 0.5 ≤ score < 1.5 → LLM disambiguate (top-3 candidates)
   - score < 0.5 → LLM free annotation
4. PMID gate: search PubMed for cell_type + markers, 0 refs → confidence=low
5. Name normalization against tissue_cell_types

## Orchestrator Decision Logic

The orchestrator sees per-cluster: cell_type, top_markers (10), trust,
alternative, should_drop, low_quality_cell_pct, score, n_matched, plus
QC metrics (n_cells, mean_genes, mean_counts, pct_mt, qc_flags).

**Structural check uses separation_diag metrics, NOT cluster counting:**
- `separated_types[].marker_jaccard > 0.3` → **annotation error** → correct_annotations
- `misannotated[].marker_jaccard ≤ 0.3` → misannotation → correct_annotations
- Same-type clusters with LOW Jaccard = legitimate biological subtypes → accept

**Over-clustering (Jaccard > 0.3) = annotation error, NOT resolution error:**
When same cell_type appears in multiple distant clusters with high marker
overlap (Jaccard > 0.3), the clusters are well-separated and biologically
distinct — they were mislabeled as the same type. The fix is to relabel
each cluster to its correct distinct cell_type (correct_annotations), NOT
to lower resolution (adjust_resolution). Clustering is fine; annotation
is wrong.

**Programmatic auto-correct (safety net) — v2 (2026-09-15 rewrite):**
If CP returns `correct_annotations` but `annotation_corrections` is empty,
OR if CP `accept`s while over-clustered types remain, `_auto_correct_overclustered()`
runs automatically:
1. Scores each cluster's FULL key_markers against tissue_cell_types (not unique)
2. Requires: new_score > current_score + 0.5 AND new_score > 1.0 AND >= 3 matched
3. UMAP distance check: cluster close (dist<3.0) to sibling → same population, keep
4. No LLM fallback (removed to reduce non-determinism)
5. Respects `skip_clusters` — won't override clusters the CP already corrected

See `references/over-clustering-correction.md` for full algorithm.

## Quality Flags

| Flag | Meaning |
|------|---------|
| `low_quality` | mean_genes<800 or mean_counts<3000 or MT%>20 |
| `unannotated` | Top markers are ENSMMUG |
| `ribosomal` | Top markers are RPS/RPL |
| `te_dominated` | Top markers are TE elements (only flagged with other QC issues) |
| `unknown` | Cannot determine cell type |

te_dominated alone does NOT trigger filtering — scTE data has real
ERVK_high/Alu_high populations.

## Pitfalls

### ✅ UMAP style: axes on, grid off + plot-only refresh
User style: UMAP figures keep coordinate axes (spines, numeric ticks, UMAP1/UMAP2) but NO gridlines. `ax.grid(False)` in `_umap` (modules/scanpy/bin/plot.py) enforces it — scanpy 1.11 `sc.pl.umap` in scanpy.sif leaves gridOn=True in that call shape even though rcParams say otherwise. To refresh report UMAPs WITHOUT re-running LLM annotation: write a scratch driver that imports ScanpyPlotter and repeats mode_auto's final plot calls against the final h5ad, run via `apptainer exec --bind /data/16T /data/16T/Database/env/scanpy/scanpy.sif python driver.py` (/data/16T is NOT auto-bound), generate into scratch, verify, then copy only affected files over. Final h5ad equals iteration-01 state when the run ends `outcome: clean` in iteration_summary.txt.

Marker-panel refresh (`plot_markers`): it DELETES `<plot_dir>/marker/` (shutil.rmtree) before writing — always point the driver at a scratch plot dir and copy back only the target cell-type PNG. Pass the full final annotation dict (cluster -> {cell_type, key_markers}) or the cluster-ref panel changes (figure title `[C5]` picks up extra clusters when stale labels are used); take labels from h5ad obs / annotation_report.tsv final rows, never from `audit_report.json` iteration snapshots. The LLM tissue-panel base (canonical_map) IS on disk: `<reports>/table/audit_report.json` carries `tissue_cell_types` ({cell_type: [genes]}) and `marker_supplement` (mirrored by `table/marker_supplement.auto.json`) — load both from there and pass them to `plot_markers`; only reconstruct panel order from the old figure if that file is missing. `marker_supplement.auto.json` is regenerated every run; a human `-X marker_supplement` JSON overrides per cell type and is the durable edit point.

### ✅ UMAP "分散过度/太散" — diagnose the layer, then re-embed without re-clustering
A terse figure complaint ("分散过度") can come from three layers; get numbers for each before proposing a fix: (a) embedding params, (b) one cell type sitting in several distant islands, (c) figure composition (point size, legend width, margins). The pipeline hardcodes `sc.tl.umap(min_dist=0.1, spread=0.8)` (scRNAseq.py) — min_dist 0.1 collapses clusters into tight islands floating in large gaps, the classic "分散" look. Re-embed from the STORED neighbors graph: `sc.tl.umap(adata, min_dist=0.5, spread=1.0)` — no re-clustering, no relabeling — then re-render every figure that carries UMAP coordinates in the same pass (root `annotate_umap_*`/`cluster_umap_*` + the whole `marker/` dir), backing up originals first. Full recipe, exact plot call shapes and the stale-figure scope table: `references/umap-embed-refresh.md`.

Same-type-in-distant-islands is decided by evidence, not aesthetics: keep marker-supported labels and split/relabel only when marker evidence contradicts (naming口径 is a user decision point). See `references/annotation-error-patterns.md` "Label-dispute evidence" and run `scripts/cluster_label_evidence.py`. Likewise, colors interleaved between neighboring types along a known continuum (arterial↔capillary zonation: transition clusters carrying one side's program but the other side's canonical markers, with kNN edges crossing labels) are honest presentation the user accepts — do not relabel transition clusters to make colors tidy.

### ❌ Locus multi-mapping artifact creates phantom clusters — never relabel to match it
Homologous gene families (clustered protocadherins, olfactory receptors, histone clusters) can receive replicated multi-mapping counts: every locus gene becomes a near-copy of the same feature. The values are NEAR-identical (equal to 2 decimals, tiny per-gene unique reads), NOT byte-identical — an exact column-hash test misses them. When those genes enter the HVG set they stack variance (a 14-gene block = one feature counted 14x) and peel off isolated islands whose top DEG is the entire locus. Detection: near-perfect collinearity — all locus genes correlate ≈1 with each other AND with the cluster indicator (observed: 14 Pcdhα genes each corr=0.925 with the C21|C30 indicator vs 0.66 for the best real marker), 100%-vs-0% prevalence split against all other clusters, sibling subfamilies (e.g. Pcdhb vs Pcdha) negative, lineage markers still present. The island cells keep their true subtype program — labels stay marker-based (never rename a cluster to match the artifact); if the figure looks scattered, exclude the locus from HVG/PCA before re-embedding. Probe: `scripts/cluster_label_evidence.py --locus-prefix Pcdha`.

### ✅ anndata write_h5ad fails on nullable-string columns
Re-writing a run's h5ad (re-embed, overrides) raises `RuntimeError: anndata.settings.allow_write_nullable_strings is False` when raw/var carries a nullable-string column (e.g. `gene_barcode` in scTE outputs). Set `anndata.settings.allow_write_nullable_strings = True` before `write_h5ad`; write to `<path>.tmp` then `os.replace` so an interrupted write never corrupts the original.

### ❌ Identity checks against `var` only — auto-h5ad `var` is the HVG subset
`f['var']` in a mode_auto output holds ONLY the HVGs used for clustering
(e.g. 3000 rows); "gene not in var" means "not an HVG", NOT "gene absent".
Marker/identity/contamination probes must read `raw/X` + `raw/var` (full
gene space) or they report false absences and silently zero the gene in
fraction scores. `raw/X` is ALREADY log-normalized — score its values as-is;
re-wrapping them in log1p(CPM) compresses away between-type signal. Pairings
are fixed: `layers/counts` (true counts) with the 3000-row `var`, `raw/X`
with `raw/var` (79k) — crossing the pairings mis-pairs gene indices and
silently scores the wrong columns. String columns are HDF5 groups in three
layouts — categorical `{categories, codes}`, nullable `{values, mask}`
(index key e.g. `gene_barcode`), or a plain dataset; the reader must handle
all three.

### ❌ Per-cell marker-score classifiers as the adjudicator (ceiling ~0.8 on snRNA)
Deciding per cell "which type is this" by comparing mean marker scores fails
systematically on single-nucleus data and must not drive bulk relabeling:
plain z-means bias toward RARE types (a dropout gene contributes a large
negative z), un-centered scaling biases toward ABUNDANT types (ambient
transcripts score everywhere), and clipped-z (max(z,0)) fixes both but caps
at ~0.8 core accuracy from genuinely shared genes (Tagln/Acta2/Dcn/Aqp1/
Klf2/Ppp1r12c are real in more than one type). Signature sets must drop
shared genes and, for supertypes ("Myofiber"), use genes universal to all
subtypes — fast/slow-specific genes make each subtype under-express half its
own signature. Adjudicate at BLOCK level instead: DBSCAN-split the cluster,
print a per-gene core-vs-block table (tight markers only), move a block only
when its own-type markers collapse to ~0 AND its out-of-cluster kNN majority
agrees; any classifier used as evidence must first pass a core-accuracy gate
(≥0.95 on DBSCAN cores) or it reports without moving anything. When the user
flags several panels as 同类毛病, audit ALL clusters in one pass (block census
+ identity table per cluster) instead of fixing one panel per round trip, and
the verdict accounting must SUM to n_cells (core-keep / block-moved /
scattered-kept) — an audit that leaves cells undecided is unfinished.
Reusable CLIs now live in the repo —
`src/scRNAseq/scripts/python/utils/cluster_identity_adjudication.py
audit|adjudicate` (DBSCAN blocks, per-block evidence table, kNN-vote moves,
dry-run) and `knn_basin_sweep.py` — use them instead of rebuilding probes per
session.

### ❌ Trusting vision output for UMAP geometry claims
The vision model misjudges cluster region membership on UMAP panels (reports
a scattered cluster as compact, invents or misses second islands). Use it to
read LABELS printed on figures; adjudicate geometry numerically — kmeans
split of the cluster's UMAP coords + radius-1.0 neighborhood census + kNN
edge composition — before claiming where cells sit or that a panel is clean.

### ❌ Cluster counting as structural check (violates biology)
Same cell type in multiple clusters is NORMAL (proliferating vs quiescent
subtypes, CD4+ vs CD8+ T cells). Use Jaccard/max_distance from
separation_diag, not simple cluster count.

### ❌ Orchestrator prompt too complex → empty action
If prompt exceeds ~4K tokens, LLM returns empty `action` → defaults to
"accept". Keep prompt focused on compressed state + short action descriptions.

### ❌ PubMed query too specific
`{gene} AND {cell_type} AND {tissue}` fails on real markers.
Use `{gene} AND {cell_type}` (no tissue) for verification queries.

### ❌ resolution=0.4 too low for subtypes
Granulosa subtypes (cumulus, mural) merge at low resolution.
Default is 1.0 (scanpy default). NO recommended range exists —
user explicitly stated "我从来没有推荐范围". Adjust based on
biological context and user direction.

### ✅ auto-n-pcs detection fixed (v2, 2026-09-15)
`detect_n_pcs` rewritten: absolute delta → relative change rate + stability.
Default is now `auto_n_pcs=True` (was False).

**mode_auto detect_diag fix (2026-09-15)**:
`mode_auto()` had two bugs:
1. Discarded detect_diag with `_` instead of saving it
2. Never called `plotter.plot_pca_variance()`
Both fixed. Any mode calling `detect_n_pcs()` MUST save diagnostics and pass to plot.

**Old algorithm** (broken): `abs(diff(vr))` with `baseline * 0.15` threshold.
The baseline was dominated by high-variance early PCs (PC1→2 delta=0.0065
vs PC10→11 delta=0.0007), so threshold was too high → triggered at PC 10-14
when there's still significant variance at PC 20-30.

**New algorithm** (方案C): `abs(diff(vr) / vr[:-1])` (relative change).
This is scale-independent — PC1→2 drops ~18%, PC20→21 drops ~6%, both
are meaningful but absolute delta hides the latter.

Detection criteria (BOTH must hold for a window):
- `median(rel_change) < 0.05` (5% per PC — already flat)
- `std(rel_change) < 0.03` (stable — no longer fluctuating)
- `require_n=2` consecutive windows (prevents one-off outlier hits)

Uses median (not mean) for robustness — a single outlier PC with 0.6%
relative change was pulling the mean below threshold at PC14.

**Results**: ovaries 11→23, uterus 10→23.

See `references/scte-auto-npcs-fix.md` for full analysis with data.

### ❌ No species → generic markers
Always pass `--species` for tissue-specific annotation.

### ❌ Step 0 returns empty → entire pipeline cascades failure
**THE most critical failure mode.** If `_query_tissue_cell_types()` returns `{}`
(0 cell types), every downstream step fails silently:
1. `_score_cluster_against_tissue_types({})` → all scores = 0.0
2. No cluster reaches "program_confident" (needs score ≥ 1.5)
3. ALL clusters fall into LLM disambiguation with no tissue reference
4. LLM guesses freely → unstable results between runs
5. Orchestrator sees all-low trust → wastes rounds on adjust/filter loops
6. Name normalization is a no-op (no reference names to normalize against)

**Root causes** (from macaque ovary run, 2026-09-15):
- LLM_MODEL env var empty → `_call_openai` falls back to `"gpt-4o"` →
  Xiaomi API returns 400 "Unsupported model gpt-4o" → `_call_openai`
  catches exception, returns `{}` → `_query_tissue_cell_types` gets
  empty dict with no "cell_types" key → `raw.get("cell_types", {})` = `{}`
- Even when model IS set correctly, LLM response is non-deterministic:
  same prompt returned 24→20→14→14→0 cell types across 5 runs
- Prompt demands "ALL cell types + PMID per marker" → heavy for some models

**Detection**: In run.log, look for:
  `Queried 0 cell types for tissue '...'`
  `score=0.00, 0 matched, source=llm` on every cluster
  `Unsupported model gpt-4o` (means LLM_MODEL not set)

**Fix implemented** (2026-09-15):
- `_query_tissue_cell_types` now retries up to 3 times on empty result
- Each retry logs LLM raw response keys + first 500 chars for diagnosis
- All retries exhausted → `RuntimeError` hard fail (no silent empty dict)
- Verified: with correct LLM_MODEL set, first attempt succeeded (21 types)

**Remaining risk**: LLM non-determinism means even with retry, quality
varies (14-24 cell types across runs). Retry handles total failure but
not quality variance.

### ❌ LLM_MODEL env var empty → fallback to gpt-4o
`_call_openai` hardcodes `model=llm_model or "gpt-4o"` (line 827).
When `LLM_MODEL` env var is unset, the fallback sends `"gpt-4o"` to the
configured API endpoint. Non-OpenAI providers (Xiaomi mimo, etc.) reject
this with 400 → `_call_openai` catches exception → returns `{}`.
**Always set `LLM_MODEL` explicitly.** Check with:
`echo "LLM_MODEL=$LLM_MODEL"` before running.

### ❌ User wants "程序主导, AI辅助" — orchestrator too heavy
The user explicitly requested reverting to commit `f6d3415` (2026-09-15).
That version has the simplest architecture:
  - Step 1: Cluster
  - Step 2: LLM annotates each cluster
  - Step 3: Quality analysis
  - Step 4: Filter or finish (iterate)
  - No orchestrator, no program scoring, no Step 2.5

Backup version that produced good results:
  `/output/luancao/scRNAseq/common/5_combine_h5ad_backup/Uterus/test/`

**Restoration workflow** (when reverting to an old commit):
1. Save current detect_n_pcs fix: `git show HEAD:path | sed -n 'start,endp' > /tmp/backup.py`
2. `git checkout <commit> -- modules/scanpy/bin/scRNAseq.py`
3. Re-apply detect_n_pcs patch on top (old version lacks it)
4. Param names differ per version: `bed1b16` uses `--max-iterations`, `--species`, `--skip-te`; main uses `--max-recluster-rounds`; `f6d3415` lacks `--species`/`--skip-te` — use `bed1b16`, never `f6d3415`
5. After restore + patch, commit and push before testing

The orchestrator adds complexity, LLM non-determinism, and often overrides
correct program annotations. User feedback: "当前AI主导的注释效果还是太一般了".

**Design preference**: Keep it simple. Program scoring (if used) drives
annotations. LLM handles only ambiguous cases. No orchestrator checkpoint.

Program scoring confidence=high clusters (score≥1.5, margin≥0.3, PMID
verified) can still be overridden by the CP orchestrator. Example: CP
changed Granulosa_Cell to Theca_Cell despite program confidence=high.
This violates the "program drives, AI assists" architecture.
Fix needed: pass program_confident set to _apply_orchestrator_decision
and reject corrections for those clusters.

### ❌ LLM non-determinism across runs
Same prompt + same model + same API → different results every run.
Step 0 returned 24→20→14→14→0→21→41→21 cell types across 8 runs.
Even with cache, orchestrator CP makes different corrections.
Mitigation: Step 0 caching eliminates one source of variance.
CP non-determinism remains unresolved.

### ✅ Step 0 caching for cross-run stability
tissue_cell_types cached to `{output_dir}/tissue_markers_{query}.json`.
Loaded on subsequent runs instead of re-querying LLM. Cache is in output_dir
(shared), NOT report_dir (per-run). Query sanitized: spaces→underscores,
parentheses removed.

### ✅ Step 2.5: Unknown cluster resolution
After annotation pass, Unknown clusters scored against tissue_cell_types.
If best score > 1.5 and >= 3 matched markers → reassign. Log: `[Step 2.5]`

### ❌ Running without --species and --skip-te on scTE data
Tested on macaque ovaries (2026-09-15):
- **Without --skip-te**: TE genes dominate DEG → clusters 8,9 labeled Alu_high.
  429 rate limiting from PubMed hits → clusters 10-19 all Unknown (12/20 flagged).
- **Without --species**: LLM gives generic annotations. No tissue-specific types
  (Theca_cell, Ovarian_surface_epithelium, Lymphatic_endothelial_cell).
- **With both** (bed1b16): 0 Unknown, tissue-specific types detected,
  162 PubMed refs (vs 89 without),19 clean clusters.

**Always use** `--species Mmul_10 --skip-te` for scTE macaque data.

### ❌ Manual marker dictionaries not scalable
Step 0 queries LLM for tissue-specific markers at runtime. No hardcoding.

### ❌ skip_te only filters HVG, NOT DEG raw
TE genes are removed from adata.raw before DEG computation via
`adata._raw = adata.raw[:, te_mask].copy()`.

### ❌ MiniMax rejects response_format=json_object
Fallback: retry without json_object, strip markdown code fences.

### ❌ PubMed XML parsing NoneType on some genes
`_search_pubmed` may log `'NoneType' object is not subscriptable` for some
gene names (TAGLN observed). The outer try/except catches it, so pipeline
continues, but results are lost. Root cause: missing null checks in XML
parsing loop. See `references/pubmed-query-pitfalls.md`.

### ❌ LLM config: expand from shell env into the four explicit flags
Treat the four LLM flags as REQUIRED CLI args — env fallback is not the
contract (argparse help may advertise `env:` names, but empty CLI values
fail with "Missing credentials", and `_call_openai`'s `model or "gpt-4o"`
fallback makes a missing model even worse). The shell env holds the
credentials in the user's `.bashrc` `LLM()` function (`LLM GLM` / `LLM
mimo` exports LLM_METHOD/LLM_MODEL/LLM_API_KEY/LLM_BASE_URL). Launch
recipe for background/systemd runs (a non-interactive shell does not
source .bashrc):
```
eval "$(sed -n '/^function LLM()/,/^}/p' ~/.bashrc)" && LLM mimo
: "${LLM_MODEL:?LLM_MODEL empty}"   # fail-loud check on all four
echo "LLM_MODEL=$LLM_MODEL"        # model/endpoint only, NEVER the key
... -L "$LLM_METHOD" -l "$LLM_MODEL" -Q "$LLM_API_KEY" -u "$LLM_BASE_URL"
```
Echo the model (not the key) into the log before the run — it is the
first thing needed to diagnose a Step-0 empty result.

### ❌ Assume user wants pipeline re-run when discussing quality
When the user says "annotation效果不好", they want to DISCUSS the problem
first — not immediately re-run the pipeline. Ask what specific issues
they see before proposing fixes or running tests.

### ❌ Reusing QC thresholds across matrices of different count scale
`-n/-U/-t` act as cluster-MEAN flags plus cell-level trimming, so retention is
threshold-sensitive: on a matrix whose count scale changed (decontaminated
counts, subset, downsampled) the calibrated thresholds can retain only a third
of the cells — the drop is count scale, not quality. Before launching,
compute per-cell pass rates of the thresholds on the ACTUAL input matrix; if
combined retention falls below ~70%, stop and present the口径 fork (keep
thresholds vs scale them) with the numbers before running. The check is
scripted: `scripts/qc_threshold_check.py <matrix.h5ad> -n 800 -U 3000 -t 20`
(chunked h5py, no scanpy needed — run inside scanpy.sif) prints medians, per-
criterion pass rates and combined retention, and reports which criterion
binds so the fork can name the threshold to scale.

**Assay type is a count-scale source too.** Single-nucleus matrices are
intrinsically low-content (median ~500 genes / ~1500 UMI with mt≈1% — a
near-zero mt median is the nuclei signature) and whole-cell-calibrated
thresholds (800/3000) can retain only ~10%: the same knobs feed the iter-1
cluster-MEAN quality flags, so one over-strict threshold flags EVERY cluster
and the gate removes most of the dataset in one round, whole cell types
included. For a new tissue/assay the probe is mandatory: calibrate at the
input distribution's knees (p10 genes / p5 counts → 300/500 on a
median-528/1480 nuclei matrix keeps ~90%) and bias to retention when the
complaint is over-filtering. Record calibrated values in
`Params.scanpy.tissue_params.<tissue>.scanpy_auto.{min_genes,min_counts,max_pct_mt}`
(scanpy.smk `scanpy_auto_param()` overlays flavor-level per tissue) instead of
per-run CLI edits. The gate's low_quality flag text still quotes 800/3000
(engine relabel convention — labels only, never the filter action); trust
decision_log's actual removed-cell counts over the flag wording.

**`-A/--auto-n-pcs` is BooleanOptionalAction with default=True** — omitting
`-A` does NOT disable it (decision_log's `n_pcs` row shows what actually ran:
"auto_n_pcs=true，实际每轮使用 11 PCs" is the tell). Disabling requires
`--no-auto-n-pcs`; verify via that decision_log row after any run that should
fix n_pcs. Small-population absorption (cells of a 100-400-cell type ending up
inside a big type's cluster) is a kNN merge-basin effect: `n_neighbors=50`
+ leiden resolution in the basin welds fat-oxidation/bridge cells into small
communities. Diagnose with a k×resolution sweep on the STORED X_pca_harmony
(engine-identical `flavor="igraph", n_iterations=2, directed=False`) scored by
true-population purity before burning an LLM run; pick a parameter inside a
clean basin, not a single point.

**Absorbed-cell amendment: relabel in place, never move coordinates.** When a
small cluster contains absorbed foreign cells (bridge population — e.g.
fat-handling myofibers merged into an adipocyte island): confirm identity in
RAW gene space, then kmeans-split the cluster's UMAP coords and reassign the
foreign lobe per kNN majority vote among its OUT-of-cluster neighbors
(fallback: UMAP-nearest other cluster) — moving `leiden`, `cell_type` AND
`llm_label` together so the cluster→type report mapping stays 1:1. A bridge
population is a STATE, not a subtype: require distinct program + specific
reproducible markers + stable own cluster + known biological entity before
naming one. Never edit UMAP coordinates to tidy a figure — that falsifies
data; traceability comes from a decision_log amendment entry + refreshed
figures. Full recipe: `references/post-hoc-cluster-amendment.md`.

**Refreshing marker panels after a cluster amendment reuses the report's
marker genes verbatim — never recompute them.** The panels' genes come from
`audit_report.json` `key_markers` (literature-verified, per-gene PMIDs in
`table/references.tsv`) and are exactly what the original PNGs print on their
subplots; re-deriving via DEG would swap curated identity markers for
expression artifacts. Regenerate with `ScanpyPlotter.plot_markers(adata,
annotations, canonical_map=ctx['tissue_cell_types'])` + re-run
`rank_genes_groups(method='wilcoxon', use_raw=True)` only for the DEG-display
figures (`annotate_rank_genes_groups`/`annotate_deg_dotplot`), which are stale
by definition once membership changes. Note `tissue_cell_types` carries
UPPERCASE human symbols that are absent from mouse `var_names` and get
skipped with a warning — the panels then fall back to `key_markers`, which is
the intended source anyway.

**When the user asks to refresh a figure, the existing PNG is the spec.**
Marker panels print their gene names on every subplot — read them off the
image and pin the refresh to them; do not re-derive content from data and do
not run provenance archaeology (code paths, LLM responses) when the artifact
itself answers the question. Verify the refreshed figure against the old one
before reporting, and keep the turnaround tight — a refresh is an execution
job, not an investigation.

### ❌ Xiaomi mimo API rate limiting after ~10 LLM calls
Each cluster annotation = 1 LLM call + 3-5 PubMed calls. With 19 clusters,
the Xiaomi API returns429 after ~10 calls. The openai client retries
automatically but subsequent clusters may still get Unknown.

**Observed** (ovaries, 2026-09-15): Clusters 10-19 all hit429 → Unknown
in the f6d3415 run. The bed1b16 run succeeded because Step 0 (tissue query)
consumed the first call, and the remaining18 calls were spaced enough.

**Mitigation**: Each LLM call takes2-3 minutes (LLM generation + PubMed
verification). Total run time ~50 minutes for19 clusters. The spacing
helps avoid429 but doesn't eliminate it.

### ❌ PMID pre-check needed for program-confident branches
Program-scored clusters (score≥1.5) also need PubMed verification.
0 refs → confidence downgraded from "high" to "medium".

### ❌ CP dismisses over-clustering as "biological heterogeneity"
When separation_diag reports over-clustering (Jaccard > 0.3), the CP
orchestrator may dismiss it: "suggests biological heterogeneity rather
than technical over-fragmentation" and choose accept or correct_annotations
without actually fixing the over-clustered types.

Jaccard > 0.3 = clusters share most markers = same cell type mislabeled.
Clustering is fine (clusters are well-separated); annotation is wrong.

Fix: prompt rewritten to say over-clustering → correct_annotations (NOT
adjust_resolution). Plus `_auto_correct_overclustered()` as safety net.

### ❌ PubMed 429 rate limiting cascades into confidence errors
PubMed search interval is only 0.35s between requests. For 18 clusters ×
5 markers each = 90 requests in ~30s → HTTP 429 Too Many Requests.

**Observed** (macaque ovary/uterus, 2026-09-13):
- 429 errors on COL1A1, VWF, RGS5, ACTA2, PECAM1, etc.
- Failed verification → confidence incorrectly downgraded
- Some clusters lost ALL marker verification

**Impact**: confidence=high → medium/downgraded for well-annotated clusters.

**Fix needed**: Add exponential backoff retry (1s→2s→4s) in
`_search_pubmed`, increase base interval to 1.0s. Current code:
```python
time.sleep(0.35)  # too aggressive
```

### ❌ Anthropic max_tokens=4096 truncates long responses
`_call_anthropic` sets `max_tokens=4096`. Long annotation prompts with
29+ tissue cell types produce responses that hit this limit mid-JSON.

**Observed** (macaque ovary/uterus, 2026-09-13):
- `Anthropic API call failed: Unterminated string starting at: line 3 column 19`
- `Expecting value: line 1 column 1 (char 0)`
- Clusters 2,3 in Uterus → Unknown due to API failure (6603 cells affected)

**Fix needed**: Increase `max_tokens` to 8192 in `_call_anthropic`
(line ~888). Add retry on JSON parse failure before giving up.

### ❌ Step 2.5 scoring uses only top 10 DEGs — fails for similar types
`_resolve_unknown_clusters` passes `n_top=len(markers)` where markers is
the cluster's top 10 key_markers. For biologically similar cell types
(Theca vs Granulosa, Stromal vs Fibroblast), unique markers may not
appear until rank 20-40 in the DEG list.

**Observed** (ovaries Cluster 10):
- Top 10 DEG: PLA2G1B,GJA1,DSP,CTSD,GAS6,NR4A2,NR4A3,IFI27,IFI27L2,CYCS
- Theca_Cell unique markers (STAR,CYP11A1,LHCGR) are at rank 15-30
- Step 2.5 scored Theca=0.48, Granulosa=0.48 → ambiguous
- With top 30 DEG, Theca would score much higher due to unique markers

**Fix needed**: Change `n_top=len(markers)` to `n_top=30` in the
Step 2.5 call, matching the main scoring pass.

### ❌ Separation check runs AFTER annotation — CP never fires when clean
The separation_diag check runs after Step 2 annotation. If iteration 2
has no flagged clusters and no over-clustering, the CP checkpoint is
skipped ("All clusters clean. Saving final results.") and misannotations
from iteration 1 are never corrected.

**Observed** (ovaries): Cluster 10 was misannotated as Granulosa_Cell
(LPM) but refined to Theca_Cell by Step 2.5 scoring (score=0.48).
However, CP never got a chance to evaluate this — iteration 2 ended
with "All clusters clean" and the run completed.

**Implication**: The orchestrator CP only fires when sensors detect
problems. If sensors miss an issue (low score but not flagged), the
pipeline accepts the result silently.

### ❌ Over-clustering detection drops resolution too aggressively
Jaccard>0.3 on Smooth_Muscle_Cell (4 clusters) triggers resolution
0.8→0.3. This can merge real biological subtypes (pericyte vs vascular
smooth muscle vs myometrial smooth muscle).

**Observed** (ovaries iteration 1): 4 Smooth_Muscle_Cell clusters with
Jaccard=0.45, max_dist=10.29. Resolution dropped to 0.3. After
re-clustering at 0.3, only 11 clusters remained — some real subtypes
may have been lost.

**Better heuristic**: Only drop resolution if ALL over-clustered types
have Jaccard>0.5 (strong evidence of true duplication). Jaccard 0.3-0.5
may indicate related but distinct subtypes — use correct_annotations
instead.

### ❌ CP says correct_annotations but returns empty annotation_corrections
LLM mentions corrections in reasoning text but `annotation_corrections` JSON
is empty `{}`. Log: "CP decision: correct_annotations" but NO "CP applied:".

Fix: strengthened prompt JSON template + auto-correct fallback when empty.

## Why auto output is fragmented / low-quality cells persist

Two auto-mode behaviors explain the two most common quality complaints.
When the user reports either, diagnose these before re-running.

**Fragmentation ("粉碎"): the continuity check RAISES resolution and short-circuits the over-clustering fix.**
`_check_cluster_continuity` (Step 3.5) flags clusters whose UMAP coords have a
gap > 2.0 with both sides ≥5% of cells. Its ONLY remedy is
`new_resolution = min(resolution * 1.5, 1.5)` → `outcome=recluster_continuity`
→ `continue`. Raising Leiden resolution makes MORE, smaller clusters — the
opposite of de-fragmenting. Crucially this branch `continue`s to the next
iteration BEFORE the separation check (Step 3.75), which is the path that
LOWERS resolution when it sees over-clustering (same cell_type in distant
clusters, Jaccard>0.3). So every discontinuity ratchets resolution up
(e.g. 0.8→1.2→1.5, capped at 1.5) and the over-clustering correction never
fires → monotonic fragmentation. Often the flagged "discontinuity" is really
doublets or the same type sitting in two places — higher resolution cannot fix
that. Fix = clean non-auto re-cluster + per-cluster annotation (see
`scanpy-scrnaseq-reclustering`), NOT more resolution. Continuity's remedy is
hardwired to one action; there is no drop/re-embed/merge branch.

**Contaminant / doublet cells persist: the filter only catches low-metric
clusters, and only trims individual cells.**
`_analyze_cluster_quality` sets `should_filter = bool(flags)`, where `flags`
come only from (a) cluster-MEAN QC (`low_genes` mean<800, `low_counts`
mean<3000, `high_mt` mean>20) and (b) the LLM's `quality_flag`
(ribosomal/unannotated/low_quality/unknown). Doublets, cross-tissue
contamination (e.g. cardiomyocyte in lung), and ambient-RNA clusters have
HEALTHY QC metrics and a confident LLM label — the suspicion lives only in
free-text `reasoning`, which the filter never reads → `flags` empty → kept.
And `filter_mode` is `"cell"` (not `"whole_cluster"`) by default, so even a
flagged cluster only loses the individual cells that fail QC (a ribosomal
cluster of 820 loses 17). Whole-cluster removal (`filter_mode="whole_cluster"`)
exists but `_analyze_cluster_quality` never sets it. Net: auto leaves
contaminant/doublet populations in and defers the drop/keep call to the human.

## Output Files

- `<output>.h5ad` — annotated AnnData
- `<output>_reports/annotation_report.tsv` — per-cluster annotations
- `<output>_reports/references.tsv` — PubMed references per marker
- `<output>_reports/audit_report.md` — Chinese markdown audit summary
- `<output>_run.log` — full execution log
- `<plot_dir>/` — UMAP, dotplot, HVG, PCA variance plots

## Reference Files

- `references/step0-cascade-failure.md` — **CRITICAL**: Step 0 empty-result cascade failure (diagnosis, log signatures, proposed fixes)
- `references/architecture-evolution.md` — v3→v14 design history
- `references/spatial-detection-lessons.md` — boundary sharpness, isolation, discontinuity
- `references/orchestrator-prompt-lessons-2026-09.md` — prompt design pitfalls and fixes
- `references/iteration-history.md` — v7→v14 bug progression
- `references/over-clustering-correction.md` — auto-correct algorithm for over-clustered types
- `references/whole-cluster-filter.md` — ambient-RNA artifact handling
- `references/name-normalization.md` — cross-tissue cell type name normalization
- `references/mixed-identity-detection.md` — holistic marker evaluation
- `references/scte-auto-npcs-fix.md` — auto-n-pcs returns 10-14 on scTE data (diagnosis, workarounds, proposed fixes)
- `references/umap-embed-refresh.md` — re-embed UMAP + consistent refresh of all UMAP-coordinate figures
- `references/post-hoc-cluster-amendment.md` — absorbed-cell relabel surgery: evidence checklist, kNN vote, figure refresh, decision_log entry
- `references/annotation-error-patterns.md` — LLM mislabel catalogue + label-dispute evidence procedure
- `scripts/cluster_label_evidence.py` — marker stats / kNN mixing / locus-artifact probe for label disputes
- Omics repo `src/scRNAseq/scripts/python/utils/` — `cluster_identity_adjudication.py` (audit/adjudicate CLI), `knn_basin_sweep.py` (k×res basin sweep), `h5ad_annot_io.py` (multi-layout readers + GeneSpace scoring): shared adjudication machinery, prefer over one-off probes

## Rules

- **No fallback logic** — if a value is wrong, fail loudly
- **No hardcoding** — tissue/cell-type knowledge comes from LLM at runtime
- **Step 0 must not silently fail** — empty tissue_cell_types = pipeline failure. Validate and raise.
- **PMID gate mandatory** — all non-trivial annotations need PubMed evidence
- **General-purpose script** — no tissue-specific modifications to the module
