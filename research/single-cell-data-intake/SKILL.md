---
name: single-cell-data-intake
description: Use when identifying/verifying single-cell .Rdata/.h5ad files, interrogating cluster identity, or curating pipeline annotation UMAPs.
version: 0.3.1
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [single-cell, seurat, rdata, data-intake, qc]
    related_skills: [proteomics-data-intake, omics-script-engineering]
---

# Single-cell data intake

Establish what a single-cell delivery actually contains before promising downstream analysis: which objects, how many cells/genes/samples, what annotations and embeddings already exist, and whether raw sequencing data arrived at all. This user receives analysis-ready deliveries (Seurat .Rdata) and asks "what is in these files" / "is the raw fastq here" — answer both concretely from the files, never from filename guesses.

## When to Use

- The user points at one or more .Rdata/.rds files and asks what single-cell data they contain.
- A data delivery needs verifying: which objects, how many cells/genes/samples, what annotations, and whether raw fastq arrived.
- The user asks what a cluster in a pipeline-produced h5ad actually is (e.g. "15号cluster是什么细胞身份"), or challenges an existing annotation ("cluster 11和8确定不是平滑肌细胞吗") — identity interrogation and label-swap audits; follow `references/h5ad-cluster-identity.md`.
- The user asks to clean an annotation UMAP — points of one label sitting inside another cell type's territory ("混进别细胞的杂点去除"). Stray detection + pipeline-style re-render: `references/h5ad-cluster-identity.md` ("Stray-point cleanup on annotation UMAPs") driven by `scripts/umap_stray_cleanup.py`. Cleanup is plot-level by default; when the user then asks for the data-level fix ("在数据层面清除"), drop the stray barcodes from the h5ad per `references/h5ad-cluster-identity.md` ("Data-level stray removal") driven by `scripts/h5ad_stray_removal.py`; a follow-up "重跑DEG" refreshes the stale DEG artifacts per `references/h5ad-cluster-identity.md` ("Refreshing DEG after cell removal") driven by `scripts/deg_refresh.py`.
- Not for running Seurat analysis or building pipelines — this is intake, inspection, and annotation/plot curation only.

## Procedure

1. Enumerate the delivery first: list the target directory, note file sizes, and search for `*.Rdata`, `*.rds`, `*.h5ad`, `*.fastq*`, `*.fq*`. Filenames often encode tissue (chang=肠/intestine, jirou=肌肉/muscle, fei=肺/lung) and suffixes like `*_inter_clu` mark integrated+clustered objects — use them only as hints, confirm from object contents.

2. Inspect the R objects with `scripts/inspect_seurat_rdata.R` (run `Rscript <scratch copy> <file.Rdata> [...]`). It works with NO Seurat/SeuratObject installed by reading S4 slots as plain attributes. It reports, per object: cells x genes, per-sample cell counts (orig.ident), cluster table, active.ident cell-type labels, reductions with dims, stored pipeline (commands), Seurat version, and meta.data columns. If the script needs adapting, copy it to the scratch dir and edit there — keep the pristine version reusable.

3. Check for raw sequencing data separately: search the whole data dir for fastq/fq(.gz) and list any archive contents (`unrar lb <archive>` / `7z l <archive>`) instead of assuming the archive matches the extracted files. Report plainly whether raw data is present. If not, note that processed objects rarely record a public accession (check meta.data columns for one anyway) and the provider is the source for fastq.

4. Report per file, in the user's language (this user writes Chinese): object name, tissue inferred from the annotation vocabulary (say it explicitly), cells x genes, sample list with cell counts, cluster count, the active.ident cell types, reductions, and the pipeline that produced the object. Mention QC/doublet state when DoubletFinder columns (pANN_*/DF.classifications_*) are present. Plain text, no markdown layout — the CLI does not render it.

5. For h5ad files: install the minimal reader once (`python -m pip install h5py anndata` into the Hermes-managed python) and run probe scripts as files via terminal (`python <script>`); the execute_code kernel is a separate interpreter and will not see packages installed from within it on later calls. Inventory with `backed='r'` first (obs columns, obsm, uns keys, raw.var.gene_type) before loading the full matrix — these h5ads run 500-800 MB. The cluster-identity workflow (including manual relabeling and verification) lives in `references/h5ad-cluster-identity.md`.

This user is the pipeline's author: when an annotation looks wrong, treat it as a possible pipeline defect — check what the annotator actually saw (uns rank_genes_groups, run logs) before judging the biology, and expect the finding to end in a code fix pushed to the Omics repo, not just a report.

## Scope and naming discipline when an annotation is challenged

The question in this class is narrow: "is THIS label correct?" Answer it per
cluster with a verdict and the numbers, nothing more.

- Answer only the clusters named. Do not propose cluster merges, a whole-dataset
  re-audit, confidence re-grading, or figure regeneration unless the user asks
  for that step — offering a restructure instead of the verdict reads as
  evasion and gets called out.
- Keep standard cell-type vocabulary. Never coin a compound name for a cluster
  (a "matrix-remodeling mural cell", an "RGS5+ pericyte-like myofibroblast"): a
  precise-sounding novel label is a bigger liability to this user than a
  standard name that is slightly broad, because it invites reviewer questions
  and signals indecision. When a rename is needed, pick the standard term that
  matches the evidence and put the caveats in the reasoning / quality_note,
  never in the name.
- When the user declares a class of evidence unreliable (poor marker
  specificity, an ambiguous panel), STOP re-running it. Re-analysing the same
  evidence reproduces the same ambiguity and burns the user's time; find an
  independent axis instead — full-gene specificity ceiling, per-cell
  co-expression, kNN composition, or reference-atlas mapping.
- "The markers are not specific" and "the annotation is wrong" are different
  findings. Shared markers do not invalidate a label when a phenotype
  COMBINATION separates the cluster (see `references/h5ad-cluster-identity.md`).
  State which of the two it is in the first sentence.
- When two sibling clusters share every identity gene and differ on only one
  axis (ECM output level, cycling state), that is a STATE difference, not a
  cell-type difference — report it as one population split in two rather than
  as two mislabelled types.

## Modifying pipeline outputs: backup-first is a standing gate

The user will call out a missing backup ("记得备份"). Backups are the FIRST executable step of any in-place modification — before analysis, asserts, or anything else that can crash: copy the h5ad to `<file>.bak<N>` (next free N, never overwriting an existing backup) and every plot you will overwrite to `<plot>_original.png`, verify each copy's size against the original, and only then modify. Write h5ads to a `.tmp` path and `os.replace` onto the target, then read the result back (shape, removed/changed barcodes as intended, `uns` colors intact) and verify before reporting success. Numbered backups accumulate during the work, but the user's preferred END STATE is one tidy canonical `<file>.bak` holding the latest pre-change state — when they ask to tidy, rename the newest backup to `.bak` and delete the stale numbered ones; never delete a backup without that ask.

## Pitfalls

- Write the R probe as a file and run `Rscript <file>` — inline `Rscript -e '...'` chained with pipes is blocked by the shell security scanner before it ever runs.
- Never call `inherits()`, `is.data.frame()`, `is.matrix()` or other dispatching predicates on loaded S4 objects when SeuratObject is absent — dispatch reaches `.requirePackage` and aborts the whole script mid-run. Read slots via `attr(obj, "<slot>")` and wrap every probe in `tryCatch`/`isS4` guards.
- Do not install Seurat just to answer "what's in this file" — attribute access yields meta.data, layers, reductions, commands, version; the install is slow and unnecessary for intake.
- The load-time warning `namespace 'Seurat' is not available and has been replaced by .GlobalEnv` is benign: the object and its slots stay fully readable.
- Load each .Rdata into its own `new.env()` and `rm()`+`gc()` between files — these objects run 200-600 MB each and accumulate fast.
- Pre-load the Matrix namespace in the probe (`requireNamespace("Matrix")`) — lazy namespace loading mid-print makes the first sparse-matrix dim line vanish from output.
- Quote delivered filenames literally (e.g. `fei_inter_clu(1).Rdata`) — parentheses break unquoted shell paths and globs.
- Seurat v5 `Assay5` has no single counts slot: per-sample matrices live under `attr(assay, "layers")` as `counts.<sample>` / `data.<sample>` plus `scale.data`, with genes in `attr(assay, "meta.features")` rownames. Older `Assay` objects use `counts`/`data`/`scale.data` slots directly — the probe handles both, do not assume one shape.
- Writing a derived h5ad from a backed read trips two pandas/anndata guards: assigning a NEW label into a categorical column (`obs[col].loc[mask] = "..."`) raises "Cannot setitem on a Categorical with a new category" — `astype(str)` the column before filling; and a backed-read obs index can come back as pandas string dtype that anndata refuses to serialize — set `ad.settings.allow_write_nullable_strings = True` (or cast to object) before `write_h5ad`. An obs-only AnnData (`X=None`, shape n×0) is a legal labels file for obs-based engine contracts.

## Support files

- `scripts/inspect_seurat_rdata.R` — the R probe described above; usage `Rscript inspect_seurat_rdata.R file1.Rdata [file2.Rdata ...]`.
- `references/h5ad-cluster-identity.md` — interrogation recipe for pipeline-produced h5ad: annotator-input recovery, feature-space traps (TE/rRNA/long-gene bias), signature + per-cell co-expression identity workflow.
- `scripts/umap_stray_cleanup.py` — stray-cell detection + pipeline-style re-render for annotation UMAPs (see `references/h5ad-cluster-identity.md`, "Stray-point cleanup" section).
- `scripts/h5ad_stray_removal.py` — data-level removal of stray barcodes from the h5ad: backup-first, atomic gzip write, both annotation UMAPs re-rendered, read-back verification (see `references/h5ad-cluster-identity.md`, "Data-level stray removal").
- `scripts/deg_refresh.py` — recompute DEG on a filtered h5ad in the pipeline's own feature space, export the full ranked table, re-render only the DEG plots (see `references/h5ad-cluster-identity.md`, "Refreshing DEG after cell removal").