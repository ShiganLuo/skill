---
name: scientific-figures
description: Use when making or restyling data figures for slides/docs.
version: 1.0.0
author: Nous Research
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [figures, matplotlib, plotting, visualization, data-viz, presentations]
    category: creative
    related_skills: [powerpoint, thesis-results-writing]
---

# Scientific Figures

Produce matplotlib data figures for this user's results presentations,
thesis, and analysis output folders — and embed them in slide decks.

## When to Use

- Creating result figures for a slide deck, thesis chapter, or analysis
  output folder (Omics/NGS results, QC, comparisons).
- Restyling existing figures (removing titles/footnotes, fixing clipped or
  overlapping labels, renaming deliverables).
- Embedding or swapping generated figures into a .pptx deck.
- NOT for reproducing published-paper figures (see paper-figure-reproduction)
  or freeform art/diagrams (see architecture-diagram, p5js).

## House figure spec (always-on)

- **No in-figure titles.** No `fig X:` prefixes, no suptitles, no panel
  titles. The slide/section title carries the message; panel identity goes
  in axis labels (ylabel/xlabel) or the legend. A bare bold `A`/`B`/`C` at
  a panel's top-left corner is the expected multi-panel identity anchor
  (the user names panels 子图C when reviewing) — descriptive text next to
  the letter is a title and gets cut; the document's caption carries the
  panel descriptions. The one sanctioned exception: when the user wants
  the analysis object identifiable from the figure itself ("标题标注是哪个
  通路"), a centered IDENTIFIER header (gene-set / signature name, official
  spelling) is the accepted title form — it is an identifier, not prose
  (the set_locus_chain convention); never extend it into a descriptive
  sentence. Bold is reserved for those panel letters — every
  other text, axis labels included, is regular weight: set
  `fontweight="normal"` explicitly on any label whose size differs from
  the ticks, because a size-up regular label reads as bold next to 8pt
  ticks and gets rejected ("NES标签不用加粗").
- **Fill the canvas.** Wasted margins or a half-empty panel reads as
  unfinished and gets rejected ("没有充分利用空间") — size panels to their
  data density with gridspec `height_ratios`/`width_ratios`, set explicit
  margins, size multi-row canvases to the row count (a 2-row figure
  stretched over a 20-row canvas reads as unfinished), and let legends
  park in verified empty pockets or just outside their own panel (inside
  the canvas — the canvas must reserve the strip, see Pitfalls).
- **In-figure text is English.** Axis/tick labels, legends, colorbar
  labels, annotation text — all English; Chinese belongs only in the
  document's caption. A figure mixing Chinese and English labels gets
  rejected ("不要用中文"). Identifiers (samples, genes, conditions,
  signature names) stay in their official spelling. Recurring statistical
  annotation terms use the standard renderings in
  references/figure-text-vocabulary.md (mean ± SD, test names, group
  nouns) — don't re-derive wording per figure. When refreshing existing
  figures that were produced with Chinese face text, change ONLY the
  figure-face strings in the plotting script (labels, titles, stat names);
  code docstrings and comments stay as they are, rerun only the plotting
  script(s), and report the regenerated files.
- **No footnote/caption text on the image.** Sample sizes, test caveats
  ("n=1 per group", "paired Wilcoxon = direction consistency, not
  population significance"), and method notes go in the companion methods
  document or the PPT speaker notes. Data annotations (point labels like
  `chr3p 47.0 kb (youth)`, statistic values like `NES = 1.77, p = 3e-4`)
  stay — they are data, not prose.
- **Annotation scope matches the claim object.** When labels cover only a
  subset (e.g. threshold-passing hits), the subset must be answerable from
  the figure plus its companion README — "why are only up genes labeled"
  must never require asking. When the figure's grammar already distinguishes
  the subset (fill state, colour, line style), do NOT also print gate prose:
  subset definitions, row gates ("edges = top 14..."), and direction notes
  ("positive = stronger in...") live in the companion methods README and get
  deleted from the figure on sight — a legend title is a category name, not a
  prose channel. When the grammar does NOT distinguish the subset, add the
  encoding rather than prose. Either way the unlabeled side is verified to
  hold nothing the claim needs (e.g. zero significant down-side hits).
- **A custom figure standing beside pipeline output inherits its
  conventions** — first inventory what existing pipeline figures already
  render (the output dir's .sh receipts name the figure types and their
  generating scripts); the custom figure's delta is only the arrangement or
  panels the series lacks (a cross-layer panel, a multi-set grouping), never
  a re-vocabulary of content the series already draws. Same stat-axis terms
  (`padj`), same direction encoding
  (pipeline GSEA plots mark up/down as red/blue Positive/Negative rank
  strips). Mixed vocabularies or new encodings in one figure series get
  rejected. When one figure COMBINES two source figure types (e.g.
  set_locus_chain slope panels + lr_chain dumbbell panels), each panel
  group keeps ITS source vocabulary and its own panel-owned legend spells
  out that encoding; the companion README states which vocabulary governs
  which panel group — two vocabularies with named ownership beat one
  blended vocabulary nobody recognises. When the source module already
  renders the figure type, read its plotting source before designing labels
  and match its LABEL PLACEMENT, not just its colours: each identifier
  prints once across the stacked panels (full contrast names on the slope
  x-axis only; companion strips carry the source's short tags, `A ORA up`-
  style) — the same identifier repeated on two stacked panels draws the
  duplicate-label rejection. Statistic SLOTS follow the source too: the
  reference's matrix cell carries the reference's statistic with its own ns
  convention (e.g. ORA padj + `ns` suffix) and its significance encoding
  (filled/hollow points = GSEA padj) — dropping a substitute statistic into a
  familiar slot is the same rejection in another form. Reproduce such blocks
  from the module's own plotting source: the output dir's .sh receipt names
  the generating script; copy its colour constants, paint functions,
  label-dodge algorithm and short-tag vocabulary verbatim instead of
  re-deriving look-alikes.
- **No version numbers in output filenames.** `fig8_telomere_gaps.png`, never `_v2`. Supersede in place; script filenames may keep versions for provenance. Intermediate/superseded PNGs do not linger in the deliverables folder.
- **Chromosome naming in figures follows the assembly's chr-style alias** (chr1..chrN, chrX, chrY) — resolve accessions through the genome config `chrom_alias` map (source: NCBI assembly report) or its values; never print raw accession contigs (NC_*.1) in tick labels. Manhattan-style x axes concatenate chromosomes in assembly order with small spacers and short 45°-rotated alias ticks.
- Legends never cover data or significance brackets. A legend attaches to
  the SMALLEST unit that shares its encoding (one panel, or one row's
  panel group) — a panel-owned legend floated figure-level reads as
  global and gets rejected ("明明是子图C的图例,为什么要放在最上方让人误会").
  Legend handles must match the panel's mark: dot markers for scatter
  panels, rectangles for bars/heatmaps —  mismatched marks get rejected
  ("子图C是圆点,你的图例为什么是长方形"). A legend must explain EVERY
  encoding the figure uses: when a figure gains an encoding (fill state,
  a second colour family, an `ns` marker), the legend stays incomplete
  until each encoding has an entry ("图例不完善"). A figure-level legend
  strip over panels is presented as CATEGORIZED blocks with their own
  headers (e.g. `cell type`, `trajectory`, `ORA cell`), each block spread as
  a single row across the strip width (bunched blocks leaving the right side
  empty draw "没有充分利用横向空间"), separated from the panels by
  ~0.03–0.05 fig fraction (more reads as empty ("空白空间太大"), less as
  cramped) — a flat mixed entry list sitting on the panel titles reads as
  unsorted ("没有分类排布"). A legend attached to a LOWER-ROW panel goes
  below that panel's x-axis (single row, spread across the panel width) —
  parked above the panel it invades the row above's below-axes text
  ("侵入上面两个子图的空间").
- **Annotation text is never boxed.** No white bbox/background behind
  value labels, medians, or callouts — boxed text reads as an ugly
  occlusion patch and gets rejected ("文字为什么搞了一个白底"). Place
  labels in genuine whitespace: above the mark's top (e.g. just under the
  axes ceiling), or beside a reference line. Center-line markers (e.g.
  medians on violins/boxes) are thin short gray dashes (lw≈0.9,
  half-width≈0.2 of category spacing), never thick black bars — the
  number lives in the whitespace label, not on the bar.
- **Comparison figures print every unit's claiming statistics, not only
  the significant ones.** When one figure ranks or grids N units, each
  unit's key numbers (e.g. NES + padj per method) are annotated for all
  N, n.s. included; significance is an encoding (fill, weight, color),
  never the presence/absence of the number. Annotating only the
  significant rows draws the "缺乏信息" rejection — the reader needs the
  n.s. values to judge the comparison. Non-significant drawn elements
  print their value plus an explicit `ns` tag (a flat grey block carrying
  `padj = …` and `ns`, set_locus_chain convention); rows whose elements
  carry NO significant statistic anywhere are dropped at the data level
  (row gate) — an all-grey row draws "没必要绘制". Undrawn rows stay in
  the companion TSV behind a drawn flag.
- Statistical honesty travels with the figure: the caption that ships
  (notes/methods doc) states n per group and what the test does/doesn't
  show. When the FIGURE itself makes the statistical claim, the figure
  carries the statistic: NES/p/padj annotate the claiming panel, and a
  "not significant" message needs the visual proof — the permutation null
  against the observed line. A clean positive ES curve annotated only
  "ES = x" reads as SIGNIFICANT and gets challenged ("图上有任何元素体现吗").
  And when the claiming statistic is NULL (e.g. a visible ES curve with
  padj ≈ 1), never ship the claiming chart with its number hidden —
  re-encode that panel as descriptive evidence carrying no p-value claim
  (barcode / rug / density of set members on the same axis), put the
  inferential claim on the test that IS significant (e.g. ORA k/K, padj),
  and keep the null in the caption text. A p-valueless claiming chart is
  a silent overclaim. The methods doc must also carry the INFERENTIAL
  RATIONALE per test — which artifact or alternative explanation the test
  eliminates and what entitles it to bear on the claim (independent prior,
  orthogonal readout, empirical null); a definitions-only methods doc gets
  challenged with "为什么可以验证".

## Procedure

1. Verify the figure's premise before designing its message. If the
   figure argues a statistical claim or contrast ("ORA significant but
   GSEA not", "A outperforms B"), find the result table on disk or
   RECOMPUTE the test first (see references/enrichment-stat-verification.md
   for GSEA/ORA permutation checks). A claim that lives only in a script
   docstring, comment, or caption draft is not evidence — the figure's
   whole narrative hangs on it, and an unverified premise has been wrong.
2. Design one message per figure; if the figure goes into a slide, set
   figsize to the target picture frame's aspect ratio (width/height).
3. Render with the Agg backend; write the underlying data to TSV/JSON
   alongside the PNG (replots must not need recomputation).
4. Verify every rendered PNG in TWO layers. Layer 1 (structure, programmatic —
   mandatory for any matrix/heatmap figure): assert in the plotting code that
   the value matrix shape matches the tick-label counts per axis (rows↔y
   labels, cols↔x labels), confirm in the PNG that the neutral/zero baseline
   runs in the expected direction (zero rows vs zero columns, via a
   near-neutral-pixel run scan), and sample cell-center RGB per label position
   against the data TSV. Layer 2 (appearance, vision): `vision_analyze` against
   the checklist — rotated x tick labels and axis titles fully inside the
   canvas bottom; tick labels not overlapping; no text clipped at any edge;
   legend/annotations not covering data; no stale title/footnote text. Vision
   alone never clears layer 1: it rationalizes a structurally broken matrix
   into a coherent-sounding description and reports it clean.
5. Fix and re-render ONLY the figure that changed (import the compose
   script as a module and call its figure function — never the full
   `main()`), then RE-VERIFY — removing titles/footnotes changes layout,
   so a previously clean figure can break in the same pass. A full-script
   rerun rewrites sibling PNG bytes and muddies any "what changed" review.
6. Integrate: captions into speaker notes/methods doc; final filename (no
   version suffix) before embedding; verify embedded bytes == file bytes.

## Presentation content rules (house style)

- Conclusion first: slides carry conclusions with key numbers. Methodology
  rationale and Q&A ammunition go in speaker notes, not on the slide.
- Never build a "correction of X" slide unless X is visible in the deck the
  audience sees — a correction with no visible target reads as confusion.
- If slide text already states the numbers, a decorative multi-panel figure
  for the same point is droppable — keep the file, remove it from the deck.

## Embedding figures in decks (pptx)

Base tooling: the bundled `powerpoint` skill (pptx_read/edit scripts).
Integration pitfalls for figures specifically:

- `pptx_edit.py --swap-image` takes one swap per invocation (repeating the
  flag silently keeps the last) — chain one swap per invocation, then verify
  via outline image-size read-back against the on-disk file size.
- `--swap-image` keeps the picture frame's w/h: a replacement image with a
  different aspect gets stretched. Match figsize to the frame aspect, or
  resize the frame with python-pptx (keep center; height = width / aspect).
- Slide text page references ("P42", 1-based) and pptx script indexes
  (0-based) differ. After `--remove-slide`, re-scan all slide texts + notes
  for `P<NN>` refs pointing past the removed index and fix; ignore
  identifier false hits like gene names containing P+digits (REP522).

## Pitfalls

- Stacked small-multiple panels sharing an x axis collide VERTICALLY on
  y tick labels — panel i's bottom label touches panel i+1's top label,
  which the pairwise bbox probe reports as tick-vs-tick overlap. Fix by
  cutting y ticks (`locator_params(axis='y', nbins=2)`) and raising
  `hspace` before shrinking fonts; shared-scale panels need only two
  ticks to read.
- `tight_layout()` under-accounts for rotated tick labels + xlabel: reserve
  explicit bottom margin (`subplots_adjust(bottom≈0.2)` for 45° labels) or
  the label clips at the canvas edge — this is the most common break after
  removing a footnote that had been padding the bottom.
- matplotlib never wraps a long `fig.text` line; it clips at the canvas
  edge. Size text lines to figsize width or move prose to the caption home.
- Tiny-magnitude x values (~1e-4) crowd default ticks: set
  `locator_params(nbins=5)` + `ticklabel_format(style="sci")`.
- Bar value labels collide with error whiskers when sd ≈ mean (sparse
  coverage regions): place above the cap in whitespace (never a white
  bbox — boxed text is rejected), zorder high.
- A bar chart of ratios clustered at ~1.0 on a wide axis reads as "all
  equal" — annotate values or add a zoom inset, or better, show the ratio
  as a scatter against its confounder (see references/figure-patterns.md).
- Never re-run a heavy compute to restyle a figure: split compute (writes
  TSV) from replot (reads TSV). Parallelize per-region pysam work with
  `multiprocessing.Pool` over (sample, region) tasks with per-process BAM
  handles — 10-15× vs serial.
- Long container jobs: probe every input path inside the container
  (`os.path.exists`) before launching; container bind mounts often cover
  less than the host view and a missing bind wastes the whole run.
- In multi-panel grids a long rotated y-axis label in a column gap
  collides with the neighboring panel's x-axis label and tick ends.
  Compact the label to its identity core, wrap to two lines, and set
  wspace≈0.8. A full-image vision audit
  misses these text-on-text collisions: on any occlusion report, re-audit
  with region crops centered on the named panel boundary.
- **Place a panel-owned legend INSIDE the panel by emptiest-box search.**
  Draw the legend, measure its bbox in axes fractions, grid-search
  edge-anchored candidate centers (~25), count plotted points inside each
  box with 4% padding, and place at the first zero-coverage box; widen a
  dense panel via gridspec `width_ratios` to open a pocket before giving
  up. If every box covers data, fall back to just OUTSIDE that panel —
  never a figure-level float. Log the chosen anchor and covered-point
  count so verification is mechanical, not eyeballed.
- On a log axis spanning a narrow data range matplotlib labels MINOR
  ticks (2/4/6/8×10^n) and they collide into one unreadable string — set
  `ax.xaxis.set_minor_formatter(NullFormatter())` with decade-only
  majors, or widen the panel (gridspec `width_ratios`) to open the range.
- vision_analyze misreports fine detail in BOTH directions: it invents defects (phantom typos, reversed marker/bracket directions) and misses crowded-region collisions. Treat a vision verdict as a lead, not a verdict: confirm any fine-detail claim with a pixel/geometry probe (window extents, dark-column/row cluster scans, bbox hit-tests) before fixing — and before declaring PASS on a disputed detail. Vision
  additionally mis-associates DODGED end-labels with their lines (leader
  lines and crowded line-ends read as whichever label sits nearest): when
  a dispute is about which mark/line a label or style belongs to, settle
  it by inspecting the artist objects (`Line2D.get_linestyle()/get_ydata()`
  per drawn row), never by a second vision pass. A crop window that starts
  mid-text reads as "truncated" — the off-canvas probe, not a crop verdict,
  decides clipping. Ship the
   pairwise text-bbox overlap probe inside the plotting script itself (all
   `ax.texts` + `fig.texts` + drawn tick labels + `ax.xaxis.label`/`ax.yaxis.label`
   + legend texts via
   `leg.get_texts()`/`leg.get_title()`; print every overlapping pair on
   every render) AND an off-canvas check (every text bbox inside `fig.bbox`)
   AND a box-level check: every legend's `get_window_extent()` must not
   intersect the OTHER axes' boxes or another legend box, and a legend inside
   its OWN panel is legal only when zero data marks fall inside its box (the
   emptiest-pocket check, see above) — a legend row anchored just
   outside its panel can rest ON the panel border with zero text-text hits,
   which the text probe alone passes (axis labels are Text artists NOT in
   `ax.texts`; omitting them lets a legend crash into a rotated ylabel silently).
  — overlap-only probes pass while long row labels and legend strips clip
  silently off the canvas edge.
- A verdict/annotation block just under the axes ceiling needs its own
  headroom: two text lines ≈ 15–20% of the axes height. Bounded-fraction
  scatters (presence fractions whose point mass reaches 1.0) leave no strip
  at `lim = max*1.05` — points overprint the block and legibility QA fails.
  Expand the axis limit to carve the whitespace; the no-white-bbox rule
  covers verdict blocks too, so boxing is never the rescue.
- Two-line tick labels carrying identity + `(n = …)` overflow the
  per-category spacing below ~10.5 in figure width on 3-panel grids and
  overlap neighbors silently. Budget label width against category spacing
  before rendering; the in-script bbox probe is the enforcement. Stacked
  multi-line tick labels carrying full verbatim identifiers (contrast
  names, never renameable) need ~1.2 in of column width each; when a 1×N
  grid gives less, restructure to a 2×2 panel grid (or wider canvas) —
  shrinking the font below legibility fails the no-truncation rule that
  protects those identifiers.
- Greedy label-placement retry loops leak annotations: when a later offset candidate wins, every earlier kept candidate must be removed or it ships as a duplicate label that text-overlap checks miss (the twin sits elsewhere). Always verify with a per-name COUNT of drawn label texts, not just presence.
- Dodge overlapping end-labels in AXES-FRACTION space, not data units: a
  data-unit gap tuned on a tall panel silently under-spaces when the panel
  shrinks (gap stays constant in points, labels stay constant in points,
  but data-units-per-point changes). Compute the gap as
  label_height_px / axes_height_px, dodge fractions, convert back; draw a
  thin same-colour leader line from the true data position to any label
  displaced more than ~12% of the span so identity stays traceable.
- `Annotation.get_window_extent()` includes the arrow; only `mtext.Text.get_window_extent(t, rend)` (unbound) is the text-only box. Bound extents turn every leader line into a phantom text-vs-text overlap.
- Run the in-figure bbox probe BEFORE any `savefig(dpi=...)` loop: measuring after a 300-dpi save with a stale canvas renderer mixes scales and fabricates overlaps that a fresh 100-dpi draw disproves (re-verify with a fresh `FigureCanvasAgg` re-attach before believing either verdict).
- Tick labels outside the axis view interval exist in `get_*ticklabels()` but are never drawn — overlap hits against them are phantom; filter ticks to within limits before flagging. Sort the limits first: an inverted axis reports lo > hi, and an unsorted within-limits filter silently drops every drawn tick.
- A legend anchored OUTSIDE its axes (`bbox_to_anchor` x > 1) is clipped by
  the canvas whenever the owning axes' right edge sits near the gridspec
  edge and `savefig` runs without `bbox_inches="tight"` — swatch patches
  draw at the edge while every label text silently falls off, and no
  overlap probe flags it. Don't rescue with `bbox_inches="tight"` when the
  PNG is embedded at a fixed aspect (the thesis/pptx frame then stretches
  the replacement): shrink the OWNING axes' right edge (`ax.set_position`,
  right≈0.82) to reserve an in-canvas legend strip. Edge-clipping fools
  whole-image vision checks too (a PASS verdict over a legend whose text
  is entirely off-canvas) — crop-zoom the canvas edge and require the
  legend labels read back before declaring pass.
- Reserve canvas margin to the RIGHT of a vertical colorbar for its rotated `set_label` (gridspec `right`≈0.86–0.88 with `fraction`≈0.035) — at `right`≥0.94 the label clips fully off-canvas and reads as "colorbar has no label".
- Multi-figure restyle passes: run one render-loop worker per figure in
  PARALLEL, not a single serial worker for the whole set — each figure's
  probe-fix-re-render cycles dominate wall time, a serial queue
  multiplies them, and the user tracks elapsed time.
- `ax.text` at coordinates outside the axes' data limits is silently invisible (clipped, no error) — the common cause is swapped x/y on categorical charts (category index must sit on the categorical axis, value on the value axis). When vision reports a value label missing, crop-zoom to confirm, then check the text coordinates' axis order before rewriting the text.
- Heatmap wiring bugs are invisible to vision: a transposed value matrix with correctly-drawn tick labels looks like a plausible figure and passes image review while every label points at the wrong cell. Enforce structurally: `assert values.shape == (len(row_labels), len(col_labels))` before `imshow`, lock the grid with explicit `extent=` plus `set_xlim/set_ylim`, and require tick counts == cell counts. `imshow` + `set_xticks`/`set_yticks` with more ticks than cells silently stretches the view interval: the image shrinks to part of the axes and the surplus labels float over empty space.
- Cross-tree identifier spelling drifts between pipeline outputs (one
  summary writes `Smooth_muscle_cell`, the LR/counts tables write
  `Smooth muscle cell`): normalize keys at load (`.replace("_", " ")` on
  identity columns) and assert expected row counts per join — a silent
  empty subset renders as all-zero bars/blank rows while the legend still
  promises the series, and the panel reads as "no effect".
- Neutral/zero-valued cells equal the figure background: a saturated-pixel bounding box silently crops them off, shifting the derived matrix extent by up to a full cell so per-cell RGB sampling lands in the neighbor column. Derive the grid extent from the axes bbox or a known cell size, never from colored-pixel runs.
- Threshold-bin colour mapping: pick the FIRST matching bin (strictest,
  `break`). A last-match-wins loop repaints every significant cell with the
  LIGHTEST bin — the matrix still looks plausible and passes vision review
  while the encoding no longer carries significance; only a per-cell RGB
  check against the data catches it.
- Cell-centre RGB sampling must convert through the axes' actual transform:
  matrix rows usually sit on an INVERTED y-axis (row 0 at top), so a naive
  (i+0.5)/n formula silently samples the mirrored row and the check
  "validates" colours that were never drawn there. Map data cell coord →
  axes fraction via the real ylim, then to pixels.
- **A statistic can be blind to its own claimed signal — simulate before
  shipping the口径.** Detrending/self-fitting estimators (per-series
  regression residuals, series-mean centering) absorb exactly the
  slow-varying component the panel claims to show: per-series OLS
  residuals over ~5 ranks flatten a random-walk dispersion growing
  30→67 bp into a constant ~15 bp. Before committing a new statistic to
  a generator and its methods README, simulate the claimed signal under
  the generative model the claim assumes (e.g. cumulative per-step
  jitter), run the estimator on the simulation, and require the expected
  direction and magnitude to survive. If it does not, the estimand is
  wrong, not the data — stop and re-align the口径 with the user (candidate
  operationalizations estimate different quantities; the user picks),
  never deliver a panel whose estimator cannot display the phenomenon it
  is named for.
