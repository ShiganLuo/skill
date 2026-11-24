# Reusable figure patterns

Pick the pattern that carries the claim; each entry: when to use, layout,
honesty notes. All patterns obey the house spec (no titles/footnotes).

## 1. Artifact-vs-corrected scatter ("raw tracks the confounder")

Use when a raw metric's group difference may be driven by a technical
confounder (depth, cell counts, batch) and the normalized metric is the
real claim.

- One panel. x = confounder ratio (e.g. aligned-bp ratio A/B), y = metric
  ratio. Two point sets: raw (hollow) and normalized (filled).
- Reference lines: y=x dashed (raw follows it), y=1 solid (normalized
  hugs it). Annotate the single teaching-case outlier, nothing else.
- Report correlations in the legend labels (e.g. "raw (r=0.98 with depth)").
- Filter to reliable units (min coverage/marks in BOTH samples) and state
  the filter in the caption home; sparse units create ratio blow-ups that
  wreck the axis range.

## 2. Paired-region bars + dots with honest brackets

Use for n=1-per-group region-class comparisons (repetitive regions,
tiles, windows) where regions are the replicate unit.

- Per class: two bars (group means, sd), grey paired lines + dots for each
  region, pi-bracket with stars from a paired test over regions.
- Caption must say the test measures direction consistency across regions,
  NOT population significance.
- Put class-mean ratio (×N) under each pair; it is the number the audience
  quotes.

## 3. Shared-vs-specific classification scatter

Use when candidate events must be separated from systematic artifacts
(shared between samples at the same locus).

- Left: events per chromosome/locus, y = event size; artifacts = open grey
  markers, per-sample candidates = colored filled. Right: candidate size
  histogram per sample.
- Annotate only the 1-2 largest candidates; fold enrichment context
  (e.g. "33/33 in satellite arrays") into the caption home, not the image.

## 4. Raw-vs-normalized two-track region plot

Use for a single-locus teaching case (one region where the artifact is
obvious). Keep the raw track — the wrong-looking raw panel IS the
argument — and state the normalized numbers in the slide text/notes.

## Ratio readability rule

Ratios near 1.0 on a wide axis are visually indistinguishable. Either
annotate values, zoom the axis (0.8-1.2) with the full range in a small
inset, or restate as percent change in the slide text.
