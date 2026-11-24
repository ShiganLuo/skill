---
name: paper-figure-reproduction
description: Use when reproducing or auditing a published paper figure.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [figure-reproduction, literature, vision, pixel-analysis, plotting, omics]
    category: research
    related_skills: [fiberseq-region-analysis, grounded-citations, blocked-page-recovery]
---

# Paper Figure Reproduction

Deliverable: a reproduction that matches the published figure's SEMANTICS
(which color / track / label denotes which feature) and verified layout —
not merely a self-consistent plot. The published caption plus the figure
pixels are the spec; everything else is assumption.

## Procedure

1. **Pin the target panel and get the authoritative caption first.** Search
   PMC for the paper title -> PMCID; curl the article page and extract the
   caption block (locate "Figure N", strip tags). The caption names track
   order, color->feature mapping, legend entries, and any tiering scheme.
   Encode semantics from the caption; use image pixels only to resolve what
   the caption leaves open. Then read the UPSTREAM TOOL docs (the software
   that produced the original tracks — GitHub READMEs, docs.rs for tag
   crates) for score formulas and output/tag formats; when unsure what data
   a figure element uses, the article's own description plus the tool docs
   settle it — never invent a data mapping to make a picture plausible.
2. **Get the HIGH-RES figure image.** ScienceDirect CDN pattern
   `https://ars.els-cdn.com/content/image/1-s2.0-<PII>-gr<N>_lrg.jpg`
   (500 DPI, ~3000x4000). The `_lrg`-less variant and the PMC CDN blob are
   ~800 px — too coarse for legend/label work. cell.com blocks plain curl
   (challenge page); derive the PII from PMC or the DOI landing page.
3. **Compare reproduction vs original in two complementary passes.**
   - Vision passes on gridded crops (PIL ruler lines + x labels, then
     vision_analyze) to read text and map labels to coordinates.
   - Pixel analysis to SETTLE every color/semantic question: palette
     histogram of a region, color-run table along a row
     (`scripts/pixel_color_probe.py`). Cross-check ambiguous labels
     quantitatively (block widths vs a scale bar: 150 bp scale bar ->
     px/bp -> classify blocks as ~150 bp nucleosome vs ~50 bp linker).
4. **Enumerate discrepancies in three buckets**: (a) semantics —
   feature/color mapping wrong, legend entries never drawn; (b)
   data-handling bugs in the plot code (span-fill coverage, coordinate
   conversion across deletions, record dedup that drops molecules); (c)
   honest data realities (e.g. a deletion) that buggy rendering disguised
   as a plotting fault. Say which bucket each finding is in.
5. **Fix the plot code, then verify twice — after EVERY fix round.**
   Numerically: recompute the plotted quantities from raw data and assert no
   impossible geometry (e.g. feature blocks bridging a zero-coverage gap).
   Visually: pixel-level side-by-side against the source figure plus a vision
   pass checking legend<->drawing consistency, overlaps, clipped labels.
   A single self-check per round is how mismatched details survive to the
   user as "a few details still don't match".
6. **Report in the user's language (Chinese)**: what the paper shows
   (caption as evidence), what was wrong, what was fixed, what cannot be
   reproduced from the available data, and absolute file paths for the figure
   and the script. Write the detailed method documentation in Chinese into
   the repository's `docs/` directory and copy the final script and figure
   there too — the scratch workspace is pruned, the repo is not.

Support files: `references/fiberseq-figure-semantics.md` (verified Fig 2H
semantics, Ma/Aq tag spec, FIRE score formula, track stroke styles);
`scripts/pixel_color_probe.py` (row/column color probes for step 3);
`templates/paper_style_fiber_browser.py` (verified matplotlib Fiber-seq
locus-browser scaffold — reproduce with modifications).

## Always-on rules

- Every legend entry must correspond to an element actually drawn, and
  every drawn element class must appear in the legend — a swatch for a tier
  the code never emits is the same defect as a missing legend entry.
- Match the source figure's chrome exactly: if it has no coordinate axes
  or scale bars, draw none. Where an axis IS present its ticks must include
  the exact end coordinate of the locus and agree with the title; a
  a scale-bar label must equal the bar's exact length (choose round lengths). Place a scale bar at the SAME horizontal level as the content it measures (level with the zoomed fiber row, in its own lane with a clear gap ≈1/5 of the zoom width) — never floating above it or entangled with it.
- 图里只放真实数据: no decorative banners or hand-drawn schematics that
  imitate the paper. If the paper zooms a representative element, highlight
  and zoom a REAL element from the data; extra embellishments are opt-in
  CLI flags, default OFF.
- Zoom geometry encodes intervals, not decoration: the highlight box
  covers exactly the interval the zoom panel shows (never the whole track
  row), connectors run from the highlighted band's two endpoints to the
  zoom panel's two ends and must read as diagonals, and a shadow band that
  crosses the main tracks continues inside the zoom panel at the scaled
  width. Measure the pixel ratios (band : box : scale-bar) first — they
  define the mapping.
- Never reshape data to imitate the paper's look (e.g. smoothing to fake a
  silhouette) — plot the true shape, and say so when the paper's look comes
  from its data rather than its drawing style.
- No overlap between legend, title, and data — crop-verify after every
  render; a legend that "slightly covers" a track is a defect. When the top
  When the top is crowded, give the legend a figure-level row of its own. Reproduced-panel layout preference: title centered, legend exactly ONE row directly beneath the title, width limited to the track span — anchor the figure-level legend to the data axes' x-span (`get_position()` bbox + `loc="lower center"`, `ncol=n_entries`), never to figure edges.
- Explain unfamiliar jargon in one line in docs AND replies (the user asks
  what terms mean — pre-empt it).
- State scope limits explicitly (short-read tracks, multi-locus layouts,
  call tiers only when the data truly lacks per-call scores): "matches the
  paper" applies only to what was actually reproduced.

## Pitfalls

- **Never settle a color/legend/label-semantics question on one vision
  pass** — vision models confidently map letters to the wrong swatch color;
  require gridded-crop reads AND pixel-run evidence to agree before encoding
  semantics in code (this is what `scripts/pixel_color_probe.py` is for).
- **The caption is authoritative over any image reading** when they
  disagree; write the feature mapping from the caption, then confirm the
  pixels support it.
- **Coverage must come from aligned CIGAR blocks (M/=/X), never from a
  min-max span of feature marks** — span-fill fabricates signal across
  deletions and turns a real structural variant into an apparent plotting
  bug.
- **Clip read-coordinate feature blocks to aligned segments after
  read-to-ref conversion** — a block spanning a deletion in read coords
  gets stretched across the deleted reference stretch, drawing phantom
  signal over zero-coverage gaps.
- **When a locus shows zero signal mid-window, prove whether it is the
  parser or the molecules before fixing anything**: cross-check an
  independent producer of the same quantity (e.g. `ft pileup`) and the
  CIGAR (repeated large D ops = real deletion; many reads ending at one
  identical coordinate = alignment boundary, not extraction clipping).
- **Do not key single-molecule rows by read name** — supplementary
  alignments share the primary's name and overwrite it, leaving partial
  segments drawn as whole molecules; skip flag 0x900 records for per-fiber
  rows and count aggregates per record, not per name.
- **When sampling pixels to tell a smooth gradient from solid bands, sample
  EVERY row** — sampling every Nth row smears 1px band boundaries into a
  fake gradient and invites "fixing" a rendering that was already right.
- **Never declare per-call scores "absent" from the interval tag alone** —
  they often live in a sidecar tag (e.g. `Aq` B-array beside `Ma` sections),
  grouped per annotation in the interval tag's order; check the tag spec
  (docs.rs for the tag crate) and verify the sidecar length matches the
  call count before giving up on tiered coloring.
- **Match the source figure's density and geometry, not just its colors** —
  panels show a handful of well-spaced molecules, not every read; measure
  row pitch and block-height/row-pitch ratio from pixels and default to
  them, exposing denser output as an option.
- **Axes-fraction decoration (brackets, label boxes) needs
  `ax.transAxes`** — `ax.get_yaxis_transform()` keeps y in data units, so a
  0..1 bracket collapses to one data unit and silently disappears.
- **Position inset/zoom panels from the parent data axes' bbox and clamp
  inside it** — figure-fraction coordinates drift outside the plot area
  once `bbox_inches="tight"` re-anchors the canvas, so the inset visually
  "exceeds the figure"; assert content extents stay within the data-axes
  span after every render.
- **Text artists take `clip_on=False`**; `annotation_clip` exists only on
  Annotation and raises TypeError on plain Text.
- **A render job that falls to background can finish after newer renders
  and overwrite them** — on its completion notice, re-render from the final
  code and checksum the delivered copies before signing off.
- **Labels near data need crop checks**: a track label sitting in a
  crowded margin can collide with a label box until only a two-letter tail
  sticks out, and readers will ask what the tail means. Redundant labels
  belong deleted, not shrunk.
- **Element color buckets must be built AFTER exact-masking out highlight
  colors** — a pale highlight (e.g. light cyan) lands in the element bucket
  it slightly overlaps when buckets are channel-inequality rules (both read
  as b>r and merge into the purple bucket); mask highlights with an
  exact-match rule first, bucket the remaining colors second.
