---
name: scrnaseq-annotation-audit
description: "Audit cell type annotations against h5ad expression data."
tags: [bioinformatics, scrnaseq, annotation, audit, llm, single-cell]
version: "1.0"
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [bioinformatics, scrnaseq, annotation, audit, llm, single-cell]
    related_skills: [scrnaseq-auto-annotation, scrnaseq-clustering-quality-diagnosis, single-cell-annotation-guide]
---

# scRNA-seq Annotation Audit & Correction

## When to Use

- After `mode_auto` finishes, to independently verify cell_type assignments
- When reviewing any annotated h5ad for misannotation patterns
- When other AI needs structured audit output to decide corrections
- When constructing `cluster_annotations.json` for `reannotate -Y`
- When a cluster's cells split into disconnected UMAP blocks or sit in
  another cluster's territory (leiden vs geometry mismatch) — block-level
  audit + adjudication: `references/cluster-identity-block-audit.md`

## Purpose

Independent, expression-based verification of cell type labels. Reads ONLY the
h5ad's actual state (`adata.obs["leiden"]`, `adata.obs["cell_type"]`, `adata.X`,
`adata.uns["rank_genes_groups"]`) — no LLM trust, no annotation_report bias.

Produces structured JSON for downstream AI review and correction.

## Architecture

```
mode_auto → writes h5ad + audit_report.json
                   ↓
        _audit_annotations(adata, report_dir, tissue)
                   ↓
        annotation_audit.json       ← per-cluster verdicts (KEEP/RENAME/REVIEW/DROP)
        cluster_annotations_draft.json  ← actionable corrections (corrected_cell_type=placeholder)
                   ↓
        Other AI reviews draft → fills corrected_cell_type
                   ↓
        scRNAseq.py reannotate -Y draft.json (in place) → corrected auto.h5ad
                    + regenerated reports/plots in auto's own report dir
```

### Key Design Decision

`_audit_annotations` is **NOT part of mode_auto's iteration loop**. It is a
standalone verification step that runs once after mode_auto completes. Its
output is for **other AI to review**, not for mode_auto to self-correct.

## Verdict Logic

Each cluster gets one verdict based on **structural checks only** (no hardcoded
marker panels):

| Verdict | Condition | Action |
|---------|-----------|--------|
| KEEP | No structural issues detected | No correction needed |
| REVIEW | n_cells < 20 (tiny cluster) OR Jaccard > 0.3 with same cell_type cluster (possible over-split) | AI decides if merge/rename needed |
| DROP_ARTIFACT | `audit_report.json` flagged this cluster during mode_auto iterations | Likely ambient RNA artifact |

### Why no marker-based verdicts

Earlier versions used `_LINEAGE_MARKER_PANELS` (hardcoded canonical markers)
to verify annotations. This was removed because:
- A general-purpose tool should not contain tissue-specific marker lists
- Marker panels bias the audit toward tissues the developer anticipated
- LLM annotation already uses DEG-based and PubMed-verified reasoning
- Structural checks (cluster size, Jaccard overlap, iterative QC flags)
  catch the real problems without domain-specific assumptions

### Stale flag detection

`mode_auto` sometimes re-annotates a cluster on a later iteration, leaving the
`audit_report.json` flag stale. The audit flags the cluster as DROP_ARTIFACT
if it appears in the misannotated set — downstream AI should verify whether
the flag is still valid by checking the cluster's current DEGs.

## Pitfalls

### ❌ Trusting annotation_report.tsv cluster list without checking h5ad

`annotation_report.tsv` is a cumulative report from ALL mode_auto iterations,
including clusters that were later dropped by `whole_cluster_filter`. The final
h5ad may lack clusters 1, 11, 17 (Uterus_scTE) or cluster 4 (ovaries_cellranger).

**Always load the actual h5ad and check `adata.obs["leiden"].unique()` before
creating cluster_annotations.json.** User correction: "为什么你检查是否注释正确的
时候没有用h5ad,凭空猜测吗" — if you had loaded the h5ad, you would not have
included non-existent clusters in the JSON.

Detection:
```python
import anndata as ad
a = ad.read_h5ad("<auto>.h5ad")
print(sorted(a.obs["leiden"].astype(str).unique(), key=int))
```

Cross-reference with `audit_report.json` `misannotated` field to see WHY
clusters were dropped:
```python
import json
audit = json.load(open("<reports>/audit_report.json"))
for it in audit.get("iterations", []):
    for ma in it.get("misannotated", []):
        print(ma["flagged_cluster"], ma["cell_type"],
              "jaccard=", ma["marker_jaccard"])
```

Same rule for labels, not just cluster lists: `audit_report.json`
`iterations[].annotations` are per-iteration snapshots and keep pre-correction
labels (a cluster renamed later still shows its earlier cell_type there).
Take annotation state for audits and figure re-renders from `adata.obs` or
`annotation_report.tsv` final rows, never from iteration snapshots.

Even a final `annotation_report.tsv` row is not self-validating: its
`cell_type` field can contradict its own `reasoning` text when the written
label came from a different source (e.g. quality_reports) than the reasoning.
Before trusting a label, read the row's reasoning and the cluster's top DEGs;
when field and reasoning disagree, the annotation is unresolved and must be
decided from expression, not from either text.

### ❌ annotation_report.tsv 的 cell_type 列可能与其自身 reasoning 矛盾
落盘标签可能取错来源(如 quality_reports 的 cell_type 覆盖了 annotations 的结论):
report 行的 `reasoning` 写 "best annotated as X" 而 `cell_type` 列却是 Y。
审计时对照该行 reasoning 结论与 cell_type 列,不一致处以表达矩阵复核定夺。
修正走 `scRNAseq.py reannotate`(对 auto 输出的规范路径:原地覆盖 + `.bak`
备份一次 + uns 覆写审计轨迹,annotation_report/marker 图/audit/cell_type UMAP
全部重生成);覆写 JSON 顶层键只能是 cluster id,禁放 `_comment`(报 unknown
cluster id)。真实案例:Intestine C6 落盘 Gamma delta T cell、reasoning 为
CD4 T cell(Trdc 12.9% 排除 γδ)。

### ❌ Pandas Categorical: `add_categories(inplace=True)` broken on newer pandas

When a cluster override assigns a new cell_type value not in the existing
categories, pandas raises `TypeError: Cannot setitem on a Categorical with
a new category`. The fix uses `set_categories` (not `add_categories`):

```python
col = adata.obs["cell_type"]
if isinstance(col.dtype, pd.CategoricalDtype):
    if corrected not in col.cat.categories:
        new_cats = col.cat.categories.tolist() + [corrected]
        adata.obs["cell_type"] = col.cat.set_categories(new_cats)
adata.obs.loc[mask, "cell_type"] = corrected
```

`add_categories(inplace=True)` raises `TypeError: got an unexpected keyword
argument 'inplace'` on pandas 2.x. Always use `set_categories` which returns
a new Categorical.

### ❌ Expression statistics from scaled X

Auto h5ads keep `adata.X` scaled (zero-centered, negative values). `pct > 0`
on scaled X counts above-average cells, not expressing cells, and group means
can be negative — both misread as "not expressed" or "expressed" at a glance.
Compute pct/mean from `adata.raw` (log1p CP10k) or `layers["counts"]` and say
which layer a reported number came from.

### ❌ UMAP geometry claims without coordinate-layer provenance

`obsm["X_umap"]` may be a display-warped or re-embedded layer rather than the
raw embedding: hand layout adjustments (tanh/blob warps of whole labelled
groups) hide exactly the separations a geometry audit looks for, and
re-embeds can split previously contiguous blocks. Before any "cluster
separated in UMAP" claim, check `uns` provenance keys (`umap_layout_adjust`,
`*_pre_*`), report-dir tool notes and `.bak*` h5ads; audit the
pre-modification coordinates too (backup h5ad or stored `obsm` keys) and
deliver both states under distinct file prefixes. Every geometry conclusion
cites which coordinate state it comes from.

### ❌ Ad-hoc h5ad scripts: container bind and script names

Run analysis scripts with an explicit bind: apptainer auto-binds only the
CWD, so a `cd` into scratch before the run makes host data paths vanish with
`FileNotFoundError` even though the same command worked from the data root:

```bash
apptainer exec --bind /data/16T /data/16T/Database/env/scanpy/scanpy.sif python <script>.py
```

Never name a scratch script after a stdlib module (`inspect.py`, `types.py`):
the script's directory goes on `sys.path` first and shadows the stdlib module,
breaking imports deep inside anndata/h5py with confusing circular-import
errors. Use a distinct name (`check_h5ad.py`, `diag_stats.py`).

### ❌ Hardcoding marker panels in audit scripts

General-purpose tools must NOT contain tissue-specific marker lists. Marker
panels embedded in code bias the audit toward tissues the developer anticipated
and break when users run different tissue types. Use structural checks
(cluster size, Jaccard overlap, iterative QC flags) instead. If marker-based
verification is needed, it should come from external user-provided files or
LLM-generated canonical_markers (which are data-driven, not hardcoded).

### ❌ Marker panels picked for the wrong cell state read as "absent"
Naive/memory markers (Sell/Lef1/Tcf7/Ccr7-type) are silent in effector or
activated populations; their empty panels then look like failed evidence.
Select positive panel genes expressed in the population's actual state AND
discriminating vs its confusable sibling — check pct in target and fold vs
sibling in the h5ad before accepting an auto-generated supplement. Judge
panels with region-crop vision plus per-panel pct numbers; full-image vision
misreads individual small panels.

### ❌ "(exp. absent)" controls that are neither absent nor competitor-specific
A negative panel gene must be low in the target AND high in the confusable
sibling. Genes with broad detection (e.g. NK/activation genes also on cytotoxic T cells) light up in the target and contradict a correct annotation.
Verify both sides from the h5ad and drop failing genes rather than explaining
the figure afterwards.

### ❌ Paralog families (TCR constants) as lineage discriminators
Trbc/Trgc-type paralogs are individually unreliable: detection is often
pan-lineage or paralog-cross-talked and will not separate sibling lineages
(e.g. alpha-beta vs gamma-delta T). Verify each gene's target-vs-sibling
fold before use; prefer family-external markers for lineage claims. When
signal appears in the wrong cell type, run the triage in
`references/expression-artifact-triage.md` before blaming the annotation.

### ❌ OPENBLAS segfault on k-NN with many threads

`NearestNeighbors` computation in `_audit_annotations` can segfault when
OPENBLAS tries to allocate too many thread-local arrays. Fix:

```bash
export OPENBLAS_NUM_THREADS=1
```

Set this in any script that calls `_audit_annotations` or any function that
uses sklearn k-NN on high-core machines.

### ❌ references.tsv empty rows = LLM couldn't verify

Clusters with 0 rows in `references.tsv` are LLM annotations where PubMed
verification failed. This is a strong signal that the label is speculative.
Combined with expression checks, empty-references clusters should be reviewed.

## Output Files

| File | Content | Consumer |
|------|---------|----------|
| `annotation_audit.json` | Per-cluster verdict + expression data | Other AI |
| `cluster_annotations_draft.json` | Correction draft (corrected_cell_type=placeholder) | Other AI → reannotate |
| `h5ad_path` field in audit JSON | Source h5ad path (stamped by mode_auto) | Other AI for data loading |

## Usage

### From mode_auto (automatic)

mode_auto calls `_audit_annotations` at the end. No user action needed.
Output goes to `<output>_reports/annotation_audit.json` and
`<output>_reports/cluster_annotations_draft.json`.

### Standalone on any h5ad

```python
import anndata as ad
import sys; sys.path.insert(0, ".../scanpy/bin")
import scRNAseq as S

a = ad.read_h5ad("<auto>.h5ad")
a._h5ad_source = "<auto>.h5ad"  # stamped into audit JSON
S._audit_annotations(a, report_dir="<auto>_reports", tissue="Uterus")
```

### Applying corrections

After reviewing `cluster_annotations_draft.json` and filling in
`corrected_cell_type`, apply via the `reannotate` subcommand (the canonical
correction path — `annotate` mode would only write a parallel h5ad without
refreshing reports). In-place invocation (see `modules/scanpy/ANNOTATION.md`
§3 for the contract):

```bash
apptainer exec --bind /data/16T /data/16T/Database/env/scanpy/scanpy.sif \
  python /data/16T/luosg/workflow/Omics/modules/scanpy/bin/scRNAseq.py reannotate \
  -i <auto>.h5ad -o <auto>.h5ad -Y <overrides>.json -T <Tissue>
```

In-place semantics (`-i` == `-o`): original preserved once at `<auto>.bak`,
atomic replace; annotation_report.tsv, annotation_audit.json, marker plots
and `annotate_umap_cell_type.png` are regenerated inside the auto run's own
report dir — no parallel `_reannotated` artifact set. A rerun with no label
change skips the rewrite (plot-only iteration is cheap). Re-rendering the
cell_type UMAP comes free; no separate render script needed.

Override JSON contract (`ANNOTATION.md` §3.1): top-level keys must be cluster
ids ONLY — a `_comment` key (allowed in marker_supplement JSON) raises
"unknown cluster id" here. Optional per-entry fields `canonical_markers`,
`evidence_markers`, `evidence` route the renamed type into marker/evidence
figure regeneration. `original_cell_type` must match the cluster's current
label or the run fails (leiden-drift guard).

Conventions: save the override JSON as
`/data/16T/luosg/data/<tissue>_<method>_cluster_annotations.json` and the run
script next to the outputs (`scanpy_reannotate_<method>_<tissue>.sh`).

## Reference Files

- `references/expression-artifact-triage.md` — decide whether stray marker
  signal is ambient, complex/doublet carryover, paralog cross-talk, or real
  expression (decision table + memory-safe correlation recipe + embedding
  interleaving triage)
- `references/cluster-identity-block-audit.md` — leiden/UMAP 分离块排查与
  裁决:几何与身份证据口径、判定规则、修复流程、交付与待决策规范
- `references/ovary-granulosa-vs-luteal-disambiguation.md` — tissue-specific
  disambiguation example

## Rules

- **No fallback logic** — if a value is wrong, fail loudly
- **Always verify h5ad state** — load actual adata, don't trust report files alone
- **Audit is standalone** — it verifies, it does not self-correct mode_auto output
- **Draft is for AI review** — corrected_cell_type is a placeholder until AI fills it
- **Findings first, fixes after alignment** — report the diagnosis and handling
  options (keep + document, re-render only, relabel, decontaminate, delete the
  block); apply annotation changes and figure re-renders only after the user
  picks one. When the user says fix the confirmed class and defer the rest,
  act ONLY on findings with full evidence agreement and write the remainder as
  a 待决策清单 — one numbered item per finding, 2-3 lettered options plus one
  recommendation. The numbering is the user's answer channel (they reply
  "N: <decision>" per item); "补证据" means collect the named evidence and
  report back with NO data change; a decree naming a cell type ("划分为 X")
  executes as a type-directed block move to the nearest X cluster; "删除"
  executes as block-cell deletion (recipe in
  `references/cluster-identity-block-audit.md`). Record every executed decision
  in BOTH the audit README's 决议执行记录 section and the pipeline
  decision_log.md.