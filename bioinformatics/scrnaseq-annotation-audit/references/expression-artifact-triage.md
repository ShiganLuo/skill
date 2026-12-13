# Expression artifact triage: marker signal in the wrong cell type

Decide the mechanism BEFORE touching annotations or marker panels. All checks
run on the h5ad (raw log-normalized matrix + `obs['total_counts']`), grouped by
cell_type and sample_id. When the same libraries were quantified by two
routes (e.g. Cell Ranger vs a TE-aware/custom counter), run both.

## Decision table

| Observation | Mechanism |
|---|---|
| Both quantification routes show it | Real in the library; magnitude gap = counting sensitivity (intronic / multi-mapping reads) |
| Only one route shows it | Quantification artifact (ambiguous-read assignment) |
| Detection rate differs by sample within one cell type | Prep-level load (lysis / complex load varies per sample) |
| Cell-type selective within one sample (e.g. crypt/secretory types high, others clean zeros) | Physical cell association / fragment carryover — ambient is cell-type blind |
| Uniform low-level detection (5-15%) across all cell types | Ambient soup baseline |
| Foreign genes co-vary as a block (pairwise r 0.5-0.9) and anti-correlate with host identity genes | Two RNA sources mixed in one droplet (complex / doublet / fragment) |
| Suspect-positive cells have ~2x total_counts | Doublets / multiplets |
| Suspect-positive cells have equal or LOWER total_counts | Contaminant share dominates low-RNA droplets, or fragment carryover — not classical doublets |
| Absolute contaminant counts ~= one full cell's content | Whole-cell or large-fragment carryover |
| Single-digit absolute counts | Ambient |
| Suspect gene uncorrelated with lineage markers inside the true host lineage but high in all its subsets | Genuine pan-lineage transcript — unusable as discriminator (TCR constant genes behave this way) |
| Suspect gene correlates with ONE specific host gene | Read theft / misassignment from that donor |

## Procedure

1. Per-cell_type x per-sample detection table (pct>0, mean) for suspect genes
   plus lineage/housekeeping controls, in both quantifications if available.
2. Split suspect-positive vs -negative cells within the host group; compare
   median total_counts and n_genes (doublet check).
3. Co-expression: genome-wide correlation of the suspect gene within the host
   group — block structure vs single donor vs nothing.
4. Size the contamination: absolute counts estimate
   `expm1(raw_expr_sum) * total_counts / 1e4` vs a pure cell's content.
5. Only then decide consequences: block contamination is invisible to
   DEG-based annotation (dominant program unchanged) but invalidates
   negative-control panels and single-gene absence claims in affected types.

## Two populations interleaved on the embedding

When a user reports "cell type X is embedded in / mixed into cell type Y" on
the UMAP, triage in this order before touching annotations or figures:

1. Crosstab `leiden` x `cell_type`. Scattered cells of one label across many
   clusters → suspect label. One whole cluster carrying the label → the
   geometry is the question, not the annotation.
2. Confirm real embedding vs draw order: UMAP centroid of each label plus
   nearest-neighbor distance from X cells to Y cells vs within-Y spread.
3. Bidirectional marker stats on the raw layer (both X→Y genes and Y→X
   genes). Contamination is usually asymmetric in effect: the population with
   the harder, more specific markers is the true identity of its cluster; the
   shared foreign signal is carryover.
4. If the embedded population carries a whole foreign transcript block
   (decision table: block co-variation, absolute counts ≈ one full cell), the
   embedding itself is explained: the block's HVG genes dominate shared
   variance and drag those droplets into the donor's UMAP territory even when
   leiden separates them cleanly. UMAP geometry follows the contaminating
   block, not the identity program — re-labeling or re-clustering will not
   separate them; the correct output is an annotation-unchanged explanation
   plus, if needed, a re-render (draw order / outline) so the cluster reads
   as its own island.

## Memory-safe within-group correlation (sparse matvec)

```python
X = adata.raw.to_adata().X.tocsr()
sub = X[mask]
n = sub.shape[0]
v = np.asarray(sub[:, gi].todense()).ravel()
mu = np.asarray(sub.mean(axis=0)).ravel()
num = np.asarray(sub.T @ v).ravel() - n * mu * v.mean()
ss = np.asarray(sub.power(2).sum(axis=0)).ravel() - n * mu ** 2
ss[ss <= 0] = np.nan
cors = num / np.sqrt(ss * ((v - v.mean()) ** 2).sum())
```

Dense `np.asarray(X.todense())` on a full raw matrix is a ~10 GB allocation;
keep the matrix sparse and extract columns on demand.
