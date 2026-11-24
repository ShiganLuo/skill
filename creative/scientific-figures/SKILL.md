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
  in axis labels (ylabel/xlabel) or the legend.
- **No footnote/caption text on the image.** Sample sizes, test caveats
  (e.g. "n=1 per group", "paired Wilcoxon = direction consistency, not
  population significance"), and method notes go in the companion methods
  document or the PPT speaker notes. Data annotations (point labels like
  `chr3p 47.0 kb (youth)`) stay — they are data, not prose.
- **No version numbers in output filenames.** `fig8_telomere_gaps.png`,
  never `_v2`. Supersede in place; script filenames may keep versions for
  provenance. Intermediate/superseded PNGs do not linger in the deliverables
  folder.
- Legends never cover data or significance brackets; multi-panel figures
  sharing an encoding get one figure-level legend.
- Statistical honesty travels with the figure: the caption that ships
  (notes/methods doc) states n per group and what the test does/doesn't show.

## Procedure

1. Design one message per figure; if the figure goes into a slide, set
   figsize to the target picture frame's aspect ratio (width/height).
2. Render with the Agg backend; write the underlying data to TSV/JSON
   alongside the PNG (replots must not need recomputation).
3. `vision_analyze` every rendered PNG against the checklist:
   rotated x tick labels and axis titles fully inside the canvas bottom;
   tick labels not overlapping each other; no text clipped at any edge;
   legend/annotations not covering data; no stale title/footnote text.
4. Fix and re-render, then RE-VERIFY — removing titles/footnotes changes
   layout, so a previously clean figure can break in the same pass.
5. Integrate: captions into speaker notes/methods doc; final filename (no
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

- `tight_layout()` under-accounts for rotated tick labels + xlabel: reserve
  explicit bottom margin (`subplots_adjust(bottom≈0.2)` for 45° labels) or
  the label clips at the canvas edge — this is the most common break after
  removing a footnote that had been padding the bottom.
- matplotlib never wraps a long `fig.text` line; it clips at the canvas
  edge. Size text lines to figsize width or move prose to the caption home.
- Tiny-magnitude x values (~1e-4) crowd default ticks: set
  `locator_params(nbins=5)` + `ticklabel_format(style="sci")`.
- Bar value labels collide with error whiskers when sd ≈ mean (sparse
  coverage regions): place above the cap with a white bbox, zorder high.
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
