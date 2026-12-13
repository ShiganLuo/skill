# Report Figure Conventions (matplotlib)

Matplotlib figures embedded in the Omics analysis report decks (standing
user style). The scripts that produce them live in the repo source tree
(`Omics/src/<Workflow>/scripts/python/...` or `modules/<m>/bin/utils/`),
never scratch — the user re-runs them from the repo.

## Always-on rules

- **Multi-format output is a pipeline convention** (modules.md 脚写规范 #9):
  every plotting script takes a `formats` list (`image_formats` in function
  signatures, default `['png']`), saves `{prefix}.{fmt}` per entry, fails
  fast on invalid formats, and `[]` means no figure — never a separate
  on/off boolean. Rule layer: parse-time validated config list → output
  expanded per format → params forwarded as repeatable `--format`/`--formats`
  flags (regionplot is the reference wiring). This section governs figure
  CONTENT; the formats contract governs figure OUTPUT.

- `dpi=300`, white background. Label entities with FULL names ("Granulosa
cell") — never abbreviations (GE/ES/OSE/…); cluster labels carry
`id (cell type, n=N)`; statistical bar charts carry a dashed global-mean
line.
- Heatmaps, UMAPs, and other continuous color scales use red-yellow-blue
  (`RdYlBu_r` or a manual red/yellow/blue map). Bar charts are NEVER
  red-yellow-blue — plain grey bars with the one highlighted series in
  red. Do NOT invent new color schemes beyond this: the user rejected a
  bespoke sequential ramp as uglier than the plain original — decoration
  is not the fix for a broken encoding.
- **One granularity per categorical axis.** Mixing taxonomic levels in one
  panel (TE families Alu/L1/SVA beside class-level LTR/DNA and non-TE
  simple_repeat/other/unclassified buckets) reads as one inconsistent
  scale — the user flags it as wrong even when every bucket is correctly
  labeled. Keep a figure at ONE level (e.g. the primate MEI families, plus
  microsatellite when the user asks for it); excluded buckets stay in the
  events TSV, just out of the figure. When one panel of a multi-panel
  figure is subset, apply the SAME subset to companion totals panels —
  family bars over four categories beside group totals over all events
  silently disagree.
- **Measure legend-adjacent placements at the SAVE dpi (pitfall,
  2026-11).** Legend row layout is dpi-dependent: measuring text bboxes
  at `fig.dpi` (100) and saving at `dpi=300` shifts rows progressively
  (≈half a row pitch by mid-legend) so annotations land BETWEEN rows.
  Set `fig.set_dpi(save_dpi)` before the measurement `draw()`, or attach
  artists via `OffsetFrom(text_artist, ...)` so they resolve at final
  render. Verify with pixel overlap of glyph-vs-row ink bands, not
  vision (vision misreads small glyph colors and row pairing).
- **Direction phrasing is relative to the EXPERIMENTAL group (user rule,
  2026-11).** Effect direction annotations read "higher in <exp>" /
  "lower in <exp>" (在实验组更高 / 在实验组更低) — NEVER "higher in the
  control". Axis-end marks and ↑/↓ legend/label marks follow the same
  referent. DA status arrows in stacked-bar legends go DIRECTLY AFTER
  the cell-type name, one glyph per comparison in that comparison's
  color (color identifies the comparison — multi-group safe), with an
  arrow legend below mapping color → comparison ("ctrl vs exp" reading);
  never positional ↑↓ strings, never parenthetical mark encodings.
- **Real group names, always.** Never label figure groups "group1-specific (ctrl)" / "group2-specific (exp)"
  (ctrl)" / "group2-specific (exp)" — read the run's raw.json
  (`Params.<mod>.comparisons.<key>.control_group_name` /
  `experimental_group_name`, sample lists beside them) and render
  `<name>-specific` / `shared` (SUPP_VEC is ctrl-first). Take them as CLI
  args on the plot script (`--ctrl-name`/`--exp-name`) so any comparison
  reuses the figure code.
- **Data-integrity traps in figure inputs:**
  - Empty-string columns survive a TSV round-trip as NaN, and
    `astype(str)` renders them `'nan'` — every `!= ''` test then reads TRUE
    for MISSING values and a flag column plots fake 100% rates (TSD /
    TE-region panels showed all-100% bars from exactly this). Normalize
    such columns once at load (NaN/None/'nan' -> '') before any
    truthiness test.
  - A percent-stacked axis makes any category under ~1% INVISIBLE and the
    panel silently reads as "none occurred" (exon insertions at <0.1%
    vanished this way). When categories of one unit span orders of
    magnitude, draw them ALL on one log-count axis in the same panel —
    real bars, every nonzero bar labeled with its count, zeros simply
    absent. Never annotate a '0', never bolt on a separate
    "absolute count" patch panel — the user rejects both as clutter.
  - Scope a metric's figure to entities the metric is DEFINED for:
    poly(A)/TSD fingerprints exist only for L1-mediated retrotransposons
    (Alu/L1/SVA); LTR/DNA transpose by other mechanisms and were never
    annotated for them — including them paints meaningless bars.
  - **Validate marker-panel symbols against the dataset's actual
    annotation before authoring the list** (probe `raw.var_names` of the
    source h5ad, including `GENE.N`-style suffixed entries): symbols
    drift across species and filtered gene sets (in one macaque
    annotation LIN28B exists while LIN28A/SOX2 do not), and in
    row-per-marker dotplots a missing gene gets an EMPTY ROW instead of
    being dropped — ship only symbols the annotation carries, and report
    the dropped candidates.
- **Value-label consistency (2026-11 user complaint).** A log-scale bar
  chart must label EVERY bar with its count, and zero-count slots get an
  explicit gray "0" marker at the axis floor — a figure where ONLY zeros
  are marked reads as broken ("没有数据的转座子竟然标了个0，而其他的没有").
  On linear percent/ratio axes label every bar too, and zero bars print
  "0", not "0.0" — three adjacent decimal zeros fuse into one unreadable
  string at small font sizes. This supersedes the older
  zeros-simply-absent rule for grouped-bar figures; histograms and
  continuous distributions stay unlabeled.
- **Collision-proof layout (mei_plot.py layout engine, user-mandated
  2026-11: "实现一个碰撞算法，不要换一个数据就不行了，或者专门划定区域" —
  no per-dataset tuning, ever).** Never place text with hard-coded
  anchors/pads (bbox_to_anchor constants, ylim*1.18, rotation=30): they
  break on the next dataset (long branch names pushed the legend into
  the title; unrotated ticks fused into "DNAMicrosatellite"). Compose,
  finalize geometry (tight_layout), THEN adapt with renderer-measured
  geometry:
  - fit_ticks: tick rotation from measured label width vs slot width
    (ladder 0/35/50/70/90°, 90° always terminates) — apply to EVERY
    categorical axis including narrow companion panels.
  - legend_above: legend in its own band above the axes; drop ncol until
    it fits the measured axes width; title set via pad=legend_height+gap
    then a SECOND tight_layout so the padded title is never clipped at
    the figure top.
  - stack_value_labels: pairwise pixel-bbox de-collision of value labels
    (raise the upper label only, cascade rounds); raise_ylim_for_labels
    grows log/linear headroom until stacked labels fit inside the axes.
  - text_collisions(fig): audit every Text pair post-composition; gate a
    scratch adversarial harness (long branch names, flat counts,
    all-zero, single group, extreme spread) at ZERO collisions.
  - Degenerate data (empty events table) renders an explicit empty-state
    figure — never a ZeroDivisionError.

- **Two-group comparison figures: distribution vs bars by data
  granularity.** Many data points per group (loci, cells, replicate
  values) ⇒ the house `boxplot.py::plot_comparison` (box + jittered
  points + stars/p + effect size + test name + Mean/SD), vendored into
  the module's bin/ — with thousands of points the distribution IS the
  story and a mean-bar rendering of the same data gets rejected on
  sight. Aggregated counts per category (no replicates) ⇒ grouped bars
  with `bar_significance.py` brackets. Never hand-roll either: vendor
  the house scripts (see module-house-rules.md).
- Legends live outside the data area (figure-level legend above the
  panels, or `bbox_to_anchor` beyond the axes); an in-axes legend
  eventually lands on the tallest group's bars and reads as breakage.
- **Panel bleed: tick labels are drawn OUTSIDE an axes and can cover the
  neighboring panel.** In tight multi-panel layouts drop the offending
  tick labels and put category labels INSIDE the panel (e.g. a text row
  above each bar row's bars); any label crossing into an adjacent panel
  is an overlap defect the user will flag ("y轴刻度标签遮挡了左边子图").
- **Line tracks: label series directly at the line end, not with a
  legend box**, and dodge the end labels vertically with a minimum
  separation clamped into the axes (`[0.06, 0.94]`): identical curves
  with equal end values must still separate, and no label may drop onto
  the x tick labels below the frame.
- **Panels must hug their content.** Auto margins that leave dead bands
  at both ends of a category panel or between category rows get flagged
  as defects ("中间和两端留有空白"): set limits to the content extent
  (e.g. y = -0.65..n-0.55 for n category rows) and size bars to fill
  their row slot.
- **Companion-panel category order must match the main panel.** `imshow`
  runs row 0 at the TOP while `barh` puts category 0 at the BOTTOM — a
  summary bar panel beside a heatmap needs `ax.invert_yaxis()` after
  setting its ticks/labels, or every category label reads against the
  wrong row group (and vision QA will flag the swap even when the data
  are correct).
- **Reviewer-legibility fonts are PARAMETERIZED, never hardcoded per text
  call.** One base-size CLI flag (e.g. `-z/--font-size`, default ~15 at
  300 dpi) scales a role-ratio table (ticks/labels 1.00, legend 0.87, axis
  + colorbar labels 1.13, long axis titles 1.20, annotations 1.00;
  canonical: ReplicationStress `FONT_ROLES` + `scaled_fonts`). Scattered
  per-call `fontsize=` constants drift apart across refactors and cannot
  be tuned per deliverable (user: fonts too small 对审核眼睛不太好, sizes
  must be adjustable parameters). A label SHRUNK to squeeze into its slot
  (strip labels at 7pt) is a defect — rotate it 45° and size it with the
  rest. Colorbar tick labels are part of the contract (matplotlib leaves
  them at its ~10pt default otherwise).
- **No panel title when the axis label already says what the panel
  shows.** In stacked panels the title collides with the neighboring
  panel's axis label; the y-axis label carries the semantics, the title
  is redundant decoration.
- **Sibling figures align to the established figure family.** When a new
  dataset gets the same figure kind as an existing deliverable, reuse the
  family's column order, group labels and colors (e.g. fibroblast
  baseline leftmost) instead of the data's source order — the order is a
  CONFIG parameter (explicit label list, strict set-equality against the
  present columns, also driving cross-species block order and marker
  assignment), not a code reorder; if the family convention is unclear,
  state the assumed order in the report instead of inventing one.
- When the user calls a figure unreadable, the defect is almost always the
  REPRESENTATION — mixed granularity, a percent axis hiding a category,
  fake-100% data — not missing annotation. Fix the encoding itself;
  answering with decoration (new color ramps, helper panels, extra label
  scaffolding) gets rejected as uglier-than-before on top of the original
  flaw. "不符合科学,不是不够通俗" — scientific correctness of the
  encoding outranks legibility polish.
- The layout engine in `modules/sv/bin/utils/mei_plot.py` (fit_ticks /
  legend_above / stack_value_labels / text_collisions) is the canonical
  reusable implementation of the collision-proof rules below — read it
  before writing new measured-layout code.
- Verify a delivered figure by reading panel values back (vision_analyze)
  and cross-checking the arithmetic against the source table (panel totals
  must equal the subset's TSV sum). For TEXT-COLLISION QA vision is usable
  only on horizontal text: crop the suspect band and rotate it 90° before
  asking for transcription + overlap, because vision hallucinates strings
  when reading rotated axis labels and will report phantom overlaps.

## API drift guards

- `plt.get_cmap(...)`, not `plt.cm.get_cmap` (removed in matplotlib 3.9+).
- pydeseq2 `DeseqDataSet` is keyword-only
  (`DeseqDataSet(adata=adata, design="~condition")`, old shape
  `design_factors=`) — accept both with a `TypeError` fallback.
- pandas >= 2.2 deprecates the silent downcast in
  `DataFrame(index=..., columns=...).fillna(0)` — construct with the fill
  value (`pd.DataFrame(0, index=..., columns=list(...))`) instead.

## UMAP / embedding axes

UMAP/embedding figures carry REAL coordinate axes (tick numbers +
UMAP1/UMAP2 labels) — `sc.pl.umap(..., frameon=True)` alone is
insufficient on scanpy >= 1.11: the wrapper installs an EMPTY
FixedLocator, so the frame draws with no tick numbers at all; after the
call, explicitly reset
`ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(6))` (same for
y). When the user asks to add coordinates to an EXISTING delivered figure
set, fix the shared plotting helper in the repo (one `_umap` wrapper, so
future runs inherit the axes) and redraw the delivered PNGs IN PLACE (same
filenames) from the surviving data objects — and only from states whose
data still exists: auto-mode iteration snapshots (their cells were filtered
by later QC rounds; different leiden partitions) and superseded
`*_original` annotation figures whose label vectors survive in no h5ad
cannot be honestly re-rendered from the final object — leave them untouched
with a README note explaining why; re-rendering a historical state from
final data fabricates evidence.
