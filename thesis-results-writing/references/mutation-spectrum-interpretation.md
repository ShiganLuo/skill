# Mutational spectrum & signature interpretation

What each output layer of a Mutation/stability/spectrum analysis can
support, and when per-signature numbers are untrustworthy.

## Trust ladder (claims must sit at or below the layer that supports them)

1. Sample/group SPECTRUM similarity (cosine between 96-channel profiles):
   supports "same / different dominant mutational processes". At n=2 per
   group write ranges and cosines, never p-values. Cosine >= ~0.98 with
   similar SNV counts = "no detectable difference at this depth", NOT
   "identical processes".
2. De novo NMF SIGNATURES: supports "the data contain k distinct
   processes" only when rank diagnostics justify k. With few samples,
   rank > 1 usually splits ONE true signature into pseudo-signatures:
   components with mutual cosine > 0.9 that best-match the SAME COSMIC
   entry are one process — extract at rank 1 or report the family.
3. Catalog REFIT exposures: per-signature proportions are trustworthy
   only when candidate signatures are mutually distinguishable (see
   degeneracy below). Otherwise report FAMILY-level exposure and stop.

## Flat-signature degeneracy (the default refit failure mode)

- Clock-like flat signatures (SBS5/SBS40/SBS102 family) are near-
  collinear: pairwise cosine ~0.85-0.95. NNLS attribution among them is
  arbitrary — mass migrates between family members on tiny data changes,
  and a contribution cutoff (e.g. 2%) can prune the true best match while
  its mass lands on lookalikes.
- Degeneracy fingerprints: many fitted signatures each < 20% exposure;
  top signatures not reproducible across replicates OR across callset
  rescopes (a filter change reshuffles which family member tops the fit
  while family-level fractions move far less); refit cosine-to-data
  ~1.0 regardless of candidate set. Never cite per-signature proportions
  from such a fit.
- Diagnostics required before any per-signature claim: the signature-vs-
  signature cosine heatmap (exposes collinearity) and the rank-diagnostics
  curve (shows k is supported). Evidence figure for a match claim:
  per-signature best-match cosine bars against COSMIC.

## When a match claim matters (e.g. "extracted Sig1 is SBS5-like")

- Rerun refit on a NARROWED candidate set (the extracted signature's top
  cosine matches) and confirm the target signature returns — this
  separates "pruned by cutoff" from "absent".
- Match thresholds on cosine to the reference: > 0.85 strong single
  match; 0.7-0.85 family-level; < 0.7 unmatched (claim novelty only after
  family-level negatives).
- Pooled extraction across replicates describes the shared process;
  group comparisons use per-sample spectra.

## Figure rendering for 96-context panels

Per-context tick labels (96 rotated entries at fontsize 4-5 in a ~3-inch
panel) always overlap and clip — illegible at any thesis width. Label the
x axis with the six substitution classes (C>A … T>G) at their group
centers plus a "Trinucleotide context" title; clear numeric/rotated ticks
on every panel except the bottom one of a stacked grid. A 96-row
context-by-sample heatmap is acceptable evidence when its row labels are
legible at magnification; state the color scale unit in the legend. Fix
the rendering at the PRODUCING plot code so every rerun stays readable.
