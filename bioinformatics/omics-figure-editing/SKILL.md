---
name: omics-figure-editing
description: Use when editing or regenerating figures from Omics modules.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [bioinformatics, omics, figures, scRNAseq, matplotlib]
    related_skills: [scientific-figures, scrnaseq-annotation-audit, snakemake-module-config]
---

# Omics Figure Editing

Change a figure the Omics workflow produced (marker dotplots, burden
bars, UMAPs, heatmaps) and regenerate ONLY that figure. The generator
script is the source of truth: the edit must ride along with future
module runs, never live in a throwaway copy.

## When to Use

- The user asks to add/remove marker genes, panels, or layout in a figure
  an Omics module produced (e.g. "给 markers_dotplot 再加一轮 marker").
- A figure must change while sibling pipeline outputs stay untouched.
- Any request to restyle, split, or extend a pipeline-generated plot.

## Procedure

0. When the ask is a redesign with several defensible layouts ("把这两个
   子图结合一下"), render scratch mocks of each variant on the REAL data
   (house figure spec applies) and deliver the file paths for side-by-side
   comparison BEFORE touching the generator — the user picks a variant or
   subset, and only the chosen design becomes generator code. Mocks live
   in scratch, never beside deliverables. When the variants differ in WHAT
   is plotted (which statistic or encoding) rather than geometry, a
   one-line-per-option description is enough — the user picks on semantics
   and often approves a recommended combo outright; mocks are for layout
   choices.
1. Locate the generator: `search_files` the workflow's
   `modules/*/bin/*.py` for the figure basename (outfile registrations
   also name the producing script). Read the figure function to learn
   its data slots, panel/row layout, and which per-run state it needs
   (e.g. selected cluster, dominant group). An analysis dir in the output
   tree carrying its own `commands.sh` + `log/` and local `*.py` scripts
   (a hand-run analysis that reuses module `bin/` scripts) has its
   generator BESIDE the figures — there the local script IS the
   generator: edit it in place and rerun it; its commands.sh is the
   receipt.
2. Verify every gene/symbol to be added against the actual data BEFORE
   editing (see raw-slot pitfall). Resolve symbol casing to the
   annotation's convention and tell the user what you resolved.
3. Edit the generator in place (marker dict, layout params),
   `py_compile` after the edit. For indentation-sensitive rewrites use
   an execute_code text transform + py_compile, not patch.
4. Regenerate just the target figure with a driver script that
   importlib-loads the module, restores per-run state from existing
   outputs (tables/coords TSVs the module already wrote), and calls the
   figure function. The driver ships in the output tree's `scripts/`
   subdir (scripts are deliverables there); mocks and old-figure backups
   stay in scratch. Do NOT re-run the module's `main()` —
   it recomputes expensive steps and overwrites unrelated outputs (the
   user requires regeneration scope be controlled: only touched
   deliverables change). Cache stamps typically fingerprint inputs+params
   only, NOT code, so a figure-style code change does not invalidate
   them: force-rerun (`-F`) would redo the whole computation to pick up a
   style fix — the driver route is the only cheap path.
5. Back up the old figure(s) to scratch before overwriting; regenerate
   every format the module emits (e.g. set the module's image-format
   global to match existing png+pdf siblings).
6. Verify the rendered PNG with `vision_analyze`: requested
   panels/genes present, no empty rows, no clipped or overlapping
   labels; confirm mtimes changed. Report resolved gene names and any
   genes missing from the annotation (the generator prints skips).
   Cross-check the accompanying methods README / run receipt: figures,
   tables and README must all describe the same run (same parameters,
   same key numbers) before delivering.

## Text-label renames in existing figures

When the user asks to change what a label SAYS (group/state display name)
across figures, regenerate ONLY the figures that contain the string:

1. Audit first: extract the embedded/produced images, OCR-screen with
   docker `tesseract-ocr`+`tesseract-ocr-eng` (grep the exact string), then
   vision-confirm every hit AND the OCR-negative candidates — OCR misses
   small or rotated labels, so a clean OCR alone does not clear a figure.
2. Change DISPLAY labels only, through the run's own labeling surface
   (`--group-samples`, `--sample-group SAMPLE=GROUP`, group columns passed
   at run time). Module figure labels derive from the group mapping, so a
   relabeled replay covers legend/xtick text without code edits.
3. Replay the run's receipt with the relabeled args into a NEW outdir;
   never edit shared module code for a cosmetic label, never overwrite the
   old outputs.
4. Verify the change is label-only: vision-transcribe the new labels
   (exact spelling), then pixel-diff old vs new (changed-pixel bbox +
   fraction) — differences must be confined to text regions. Re-run the
   OCR screen on the final embedded bytes: zero hits.
5. Swap into the deliverable per the media-re-embed rule in
   thesis-results-writing (docx keeps its own image copy).

## Manual cluster relocation in embedding figures

When the user asks to move plotted clusters for figure clarity ("让 X
从嵌合中分离", "让这两群相互靠近一点", "X 分成了两个群,靠近衔接"): this is a presentation-layer
adjustment of data coordinates. Apply it to an in-memory copy at render
time only — never write moved coordinates back to the h5ad or encode
them in the generator (see pitfall).

1. Read the module's plotting wrapper (e.g. `modules/scanpy/bin/plot.py`
   `_umap`) and re-render with its exact style call — figsize, title
   (usually the colour column name; crop the original PNG's top strip to
   confirm), legend placement/size, frameon, locator and axis-label
   settings, `dpi=300, bbox_inches="tight"`. Loading the same h5ad keeps
   `uns['<col>_colors']`, so colors match automatically.
2. Map the geometry before choosing targets: per-type robust boxes
   (2/50/98 percentiles) plus a coarse occupancy grid to find empty
   space; then count OTHER-type cells inside the exact target rectangles
   (must be 0) — a grid bin shows emptiness but not which type fills a
   full bin.
3. Diagnose the population's internal structure BEFORE transforming: a
   group the user sees as "two cell groups" is often 3+ pieces (k-means
   on x/y plus explicit outlier clumps), and each visible piece can
   itself be bimodal. Histogram each moved population along x and y in
   0.1-unit bins — density corridors between peaks are what the eye
   reads as "split", whatever piece boundary they came from. Then
   transform by goal:
   - Relocating one unimodal island ("从嵌合中分离", "靠近一点"):
     `p' = target + r * tanh((p - median(p)) / r)`. The median-centered
     squash keeps cluster shape and bounds every stray cell within
     target±r; a raw translation drags the type's scattered outliers
     into neighboring clusters. tanh saturates — every far outlier lands
     exactly on the target±r rim — so use it only when the island is
     dense enough to absorb the piled fringe.
   - Joining split pieces ("分成两个群,靠近衔接"): reshape the WHOLE
     population with a Gaussian copula instead of shuffling pieces:
     per axis `z = clip(norm.ppf((rank - 0.5) / n), -2, 2)` (scipy
     `rankdata`), then `p' = target + sigma * z`. Cell ranks are
     preserved (the 2D arrangement survives), density becomes unimodal,
     and all pieces merge into one continuous cluster by construction.
     Choose target/sigma to keep the original footprint scale.
4. "Separate" = the island sits in empty space with a visible gap to
   every cluster. "Closer to each other" = the pair becomes mutual
   nearest neighbors with a small gap (~0.5–1 UMAP units), not touching.
   "衔接" (joined) = one continuous unimodal cluster — gate on the x/y
   histogram (no 0.1-bin corridor; largest gap between consecutive
   sorted coordinates < ~0.05), not on bounding boxes.
5. Deliver per the figure-safety rules: backup `f.bak_YYYYmmdd` beside
   the original, render to scratch first, verify, then replace and
   sha256-compare against the scratch render. Verification is two-level:
   numeric (per-population histogram continuity, nearest-other-cell
   clearance, mutual nearest-neighbor distances) plus vision — and the
   ZOOMED crop of the moved region is the vision gate, never the
   full-figure pass: a full-figure read reports "one connected cluster"
   for a population a zoom shows as three pieces, and zoomed crops
   misidentify cluster colors, so confirm any colour-group claim against
   the numeric histogram (also ask WHICH cluster is nearest to each
   moved group). Keep the adjustment script and a short README (transform
   params, placement check, and the "source coordinates untouched;
   module rerun reverts this figure" boundary) in the figure dir's
   `scripts/`.

## Running scanpy-stack scripts

No local conda env carries scanpy; run these module scripts through the
Apptainer image:

    apptainer exec --cleanenv --bind /data/16T \
      --env MPLCONFIGDIR=/tmp/mplcfg \
      /data/16T/Database/env/scanpy/scanpy.sif python <script.py>

## Figure conventions (user preferences)

- Display labels are not sample IDs: figures show the group's display name
  (the in-house totipotent-like group displays as **TLSC**, with in/pub
  subscripts where source must be distinguished) while sample IDs in data
  files and annotations keep their real names. Figure naming evolves
  independently of body-text naming — extend neither to the other without
  instruction. Figure text is pixels: renaming it is regeneration, never a
  text sweep.

- Panel names carry the biological identity the user states (e.g.
  "granulosa stem cell") — never generic labels like "additional
  markers". If the user names the biology, use their name verbatim.
- A before/after comparison figure must encode the measured change itself —
  per-cell quantity maps on one shared embedding, feature plots, or
  fold-change heatmaps. Two independently embedded layouts ("same recipe and
  seed") differ only by layout noise and read as "no difference" to the user;
  a paired-layout panel is a sanity check at most, never the effect evidence.
- Panel/subplot names that borrow cell-type vocabulary (validation marker
  panels named by lineage) get misread as annotation output when the run
  consumed no annotation. Say in the methods README which config key each
  name comes from, and prefer "... marker panel" phrasing in titles when the
  user flags the confusion.
- Gene symbol casing follows the annotation, not the user's spelling:
  macaque/mouse-style mixed case (Wnt5a, Procr) resolves to the
  annotation's uppercase form (WNT5A, PROCR). List the mapping.
- When a dotplot grows too tall, split it into two side-by-side panels
  grouped by theme (e.g. senescence/stress left, lineage/stem right)
  instead of lengthening the single panel; shared size legend below,
  one colorbar on the right panel.
- Keep a gene the user names even if it duplicates another panel (e.g.
  LGR5 in two panels); flag the duplicate instead of silently dropping
  it from the older panel — that changes content they did not ask to
  change.
- Comparison direction is written **control vs experimental** (对照组 vs
  实验组) — never the reverse — wherever a figure names a comparison
  (axis labels, panel tags, annotations). Contrast/group names appear
  verbatim: renaming, shortening, or reordering them is a change the user
  must request explicitly.
- Marginal/overlay density curves that SHARE one y-axis each normalize to
  their own peak (relative density) before plotting: the panel compares
  distribution SHAPES, and a wide-spread reference distribution ("All
  genes") flattens into an invisible baseline line under a narrow set's
  peak otherwise — the user reads that as "the curve is missing". When the
  normalization changes what the axis means, record "relative density" in
  the methods README.
- A legend row carrying data-derived names (gene-set display names can be
  40+ chars) must fit the canvas: shrink the legend font stepwise until
  it fits, and treat any text touching the canvas edge as a failed render
  — never silently let the last legend item fall off the figure.
- Multi-class legends must be findable: numeric class labels sort
  numerically (string sort scrambles 0,1,10,…), the legend title names
  what the color encodes (the label column, e.g. "Leiden cluster" in
  label-free runs), and each entry carries its class size
  ("24 (n=311)") so entries cross-reference sibling figures/tables.
  Above 20 classes tab20 starts repeating colors — take
  tab20+tab20b+tab20c (60 distinct) in order instead; fetch RGBA rows
  via `cmap(np.arange(20))`, not `.colors` (absent on the typed Colormap
  base). Before/after comparison panels carry self-explanatory titles
  ("before decontamination"/"after decontamination"), never bare
  "before"/"after".

## Pitfalls

- **A question about a figure is not an edit request.** When the user
  asks what a figure shows ("看不出谁比较谁", "这个图哪里错了") they are
  auditing, and the expected reply is an assessment first — say what the
  figure shows and name the actual defect if any. Editing the generator
  or scripts before the user confirms the fix scope repeatedly draws
  "没让你改 / 脚本不需要改" corrections, and a figure style the user
  already accepted is the baseline — a passing remark is not license to
  "improve" it. The complement: a legibility complaint (unreadable
  legend, confusing order) IS an edit request for those legibility
  elements — fix sort order, palette, legend title/entries in the
  generator — while biological label names and conclusion text still
  need alignment first.
- **When figure content seems to contradict the stated inputs, verify run
  provenance before answering.** Compare run_summary.json / receipt
  parameters (e.g. which optional input files were actually passed)
  against what the figure appears to show; the confusion usually traces
  to a stale methods README describing an earlier trial run while the
  delivered tables/figures come from a later rerun in a different mode.
  Attribute every figure element to its real source (config keys vs
  annotation input), and flag the stale document for the user to decide
  on — never silently rewrite its conclusions.
- **Check the full-gene slot for marker presence, not `var_names`.**
  Scanpy auto objects carry an HVG-subset `var_names` (~3k genes) and a
  `raw` slot with the full gene set; dotplots read `raw`. A gene that
  looks missing from `var_names` is often present in `raw.var_names` —
  searching the wrong slot produces false "gene absent" conclusions and
  markers left out. Search case-insensitively (aliases, e.g. WNT5 vs
  WNT5A) before declaring a symbol unresolvable.
- **Membership exports are the full universe with a flag, not member
  lists.** A ranked membership table (e.g. `data_ranked_set_members.tsv`)
  carries every gene plus an `in_set` boolean; unioning its whole `gene`
  column makes "set genes" equal "all genes", and the set layer then
  exactly covers the reference layer — density curve invisible, no
  background scatter dots. Build member sets from `in_set == True` only,
  in every engine and audit script.
- **A one-off plotting script is a defect, not a shortcut.** Figure
  edits that live outside the module generator vanish on the next run
  and the gap returns; if the generator's figure function cannot express
  the change, extend the generator. Scoping: this rule guards FIGURES
  whose generator is a pipeline module — a hand-run analysis dir whose
  local scripts are the documented generator (commands.sh receipt +
  README) is edited in place, not rerouted into a module. The one
  deliberate exception is manual cluster relocation (above): that change
  is a render-time adjustment of data coordinates and must NOT ride along
  with future runs.
- **Never persist a cosmetic coordinate move into the h5ad or the
  generator.** Embedding coordinates are data; writing moved positions
  back falsifies every sibling UMAP built from the same object and
  survives reruns the user expects to regenerate real output. Keep the
  transform in the render script's memory and state that a module rerun
  reverts the figure.
- **For a "bring the two closer" ask, verify mutual nearest-neighbor
  status, not just a reduced distance.** A first placement can leave a
  third cluster equidistant from the pair; ask vision which cluster is
  nearest to each moved group and tighten until the two are each other's
  nearest neighbors.
- **Bounding-box overlap is not a join.** Translating split cluster
  pieces until their bounding boxes touch or overlap still renders the
  junction empty: the eye reads density corridors, not extents, and
  each piece's internal bimodality re-surfaces as a fresh "split". Join
  by density (Gaussian-copula reshape, relocation section above) and
  gate continuity on the per-axis histogram, not on coordinates.
- **Verify from pixels, not from code.** A clean run with all genes
  "found" still ships empty rows, collapsed panels, or clipped labels;
  vision-check the final PNG before delivering. When two vision reads of
  the same region disagree (does a curve exist, which peak is taller),
  settle it with a programmatic pixel scan — `matplotlib.image.imread`,
  color-constant masks read from the engine source (palette constants
  rarely match assumed values), per-column silhouette of each layer,
  legend/spine/rug zones excluded — and trust the pixel profile over
  either description.
- **PNG bytes drift with the matplotlib environment even when data and
  code are unchanged** (antialiasing, font metrics, tight-bbox rounding).
  Byte inequality or a file-size jump does not mean the figure content
  changed; judge equivalence from the pixel-diff regions, and judge
  label-only edits by the diff being confined to text areas.
