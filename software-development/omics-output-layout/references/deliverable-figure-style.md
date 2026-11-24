# Deliverable Figure Style (this user's standing preferences)

Analysis deliverable figures are judged by the user on legibility and style
match to their reference examples. Apply these on every figure-producing
script in an Omics workflow.

## Reference-match rule

When the user names a reference output dir/file for style, port the plotting
code of the script that PRODUCED the reference (grep the repo for the old
analysis script — it usually still exists) instead of reinventing with a
library's default plot. Match file naming, CSV column schema, and figure
type exactly; library default plots read as "generic" and get rejected.

## Figure conventions

- **Effect-size / DA plots**: horizontal bars sorted by effect size, one bar
  per feature, feature names on the y-axis (long names read horizontally).
  Credible/significant = distinct colors with black edges; non-credible =
  uniform grey. X axis = the effect size with a zero reference line.
- **Stacked proportion plots**: stacked bars per sample, plus LIGHTER
  same-color ribbons (alpha ≈ 0.22-0.25) connecting equal segments between
  adjacent bars (alluvial touch). The vertical transition is a SMOOTHSTEP
  S-curve (dense x interpolation, e.g. t²(3-2t) over ~40 points), never a
  straight-sided trapezoid — straight links read as angular and get
  rejected ("连线不够柔和"). Ribbons draw first (zorder below bars).
  Compute proportions from RAW counts (crosstab), never from a matrix
  carrying a pseudocount/pre-fill.
- **No redundant axis labels**: when tick labels already name the entities
  (sample names), drop the axis label entirely instead of writing "samples".
- **Titles**: long comparison strings go on two lines
  (`TISSUE DA: <label>` + newline + `(<ref> vs <treat>)` — split at the
  opening parenthesis). Place multi-line titles OUTSIDE the axes
  (`set_title(..., pad=16)` + `subplots_adjust(top≈0.88)`): a title set at
  `y=0.97` inside the axes dips into the plot and overlaps the top y-tick
  label — tight bbox fixes clipping only, never overlap.
- **Always** `savefig(..., dpi=300, facecolor="white", bbox_inches="tight",
  pad_inches=0.3)`. Fixed `subplots_adjust` margins clip long titles and
  long category names at the canvas edge; tight bbox never does.
- Use `plt.get_cmap(...)`, not `plt.cm.get_cmap(...)` (removed in
  matplotlib ≥ 3.9).
- Legends outside the axes (`bbox_to_anchor=(1.02, 1.0), loc="upper left",
  frameon=False`) when there are more than a handful of categories.

## Validation recipe (figures are visual — check them visually)

1. Replay the figure-producing script standalone in the tool's container
   into a scratch outdir (never the real output path).
2. `vision_analyze` the PNG with targeted yes/no questions: labels clipped?
   title complete incl. closing bracket? requested style elements present?
3. Only after the visual check passes: delete the stale real outputs whose
   producing code changed, rerun the pipeline, and vision-check the real
   file once. A text-only check cannot see clipping; the user always can.
