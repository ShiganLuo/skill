# Absorbed vs Scattered — cell-level discrimination procedure

Trigger: a marker panel or UMAP suggests a focus cluster's cells sit in other
clusters' territory, or another cluster's cells carry this cluster's markers.
Three causes look identical in a figure — true cells scattered out, foreign
cells absorbed into the focus cluster, shared-program genes in neighbors — and
per-gene colorbar scaling makes moderate neighbor expression look saturated.
Decide numerically, both directions, before naming a cause.

## Step 1 — geometric tell of a multi-lobe cluster

Compare each cluster's median UMAP distance to the focus cluster's centroid
against the focus cluster's OWN median. If another cluster is CLOSER to the
centroid than the focus cluster's own cells (e.g. own p50=2.7 vs neighbor
p50=0.8), the focus cluster is multi-lobe: kmeans-2 its UMAP coords, report
lobe sizes and centroids, and profile each lobe separately.

## Step 2 — profile each lobe

Per lobe (helpers: `scripts/h5ad_probe.py`):
- engine module z scores (obs/_z_* columns when the run wrote them),
- specific-gene detection (fraction with >=2 identity genes detected),
- lineage-transcript fraction (lineage genes / total counts per cell),
- n_genes, UMI, doublet score, sample composition.

Verdict: a lobe matching the FOREIGN clusters' profile on ALL of these
(transcript fraction equal, module z ~0 or negative, same QC/UMI/doublet,
normal sample mix) = foreign cells absorbed into the leiden community, NOT
the population. A lobe with strong module z on every module = the real
population. Detection rate alone is weak evidence in single-nucleus data
(true populations can show <20% per-gene detection) — weigh module z and
transcript fraction higher.

## Step 3 — count the reverse direction

Cells OUTSIDE the focus cluster with >=2 specific genes. Usually single
digits for a clean cluster. Report this number before ever claiming "cells
were split away".

## Step 4 — shared program vs identity genes

Split the panel signature into identity genes vs programs the neighbors
really express (fat-oxidation genes in myofibers, Fabp4/Slc27a1 in capillary
endothelium, ECM in fibroblasts). Neighbors lighting up on the shared
program only = real expression, not misassignment.

## Step 5 — report and options

Report resolved numbers (lobe sizes, transcript fractions, reverse-count),
state the mechanism (shared-program subset joins the small cluster's leiden
community through shared genes in PC space; low auto-selected n_pcs worsens
boundary absorption), then offer numbered options — cell-level relabel,
re-cluster at higher n_pcs/resolution, keep-with-caveat — and wait for the
pick before touching outputs.
