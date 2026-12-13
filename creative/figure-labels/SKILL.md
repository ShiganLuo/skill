---
name: figure-labels
description: Use when labeling figure axes. Identity only, no truncation.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [figures, matplotlib, labels, style]
    related_skills: [scientific-figures, reproducible-scripts-in-output]
---

# Figure Axis Labels

Tick-label conventions for data figures (user corrections, 2026-11).
These govern axis/tick labels; the broader figure spec lives in the
user-owned `scientific-figures` skill (titles, colors, layout engines).

## When to Use

When writing or fixing tick labels / axis category labels on any
matplotlib (or plotting-library) data figure for this user.

## Rules

- **Legend/set names must be accurate renderings of the official name.** Prettified names are fine, but no truncation or dropped qualifiers: 'TNF-α' for HALLMARK_TNFA_SIGNALING_VIA_NFKB is wrong (official: 'TNF-α signaling via NF-κB'); 'Extracellular', 'Inflammatory', 'Interferon-α', 'EMT', 'Senescence' (for the SASP set) fail the same way. Pass multi-word legend strings quoted — unquoted values silently truncate at the first word in shell receipts. When unsure, use the gmt entry name verbatim.
- **Long official names must fit the legend row.** Carry the name in ONE
  legend item only; the other items stay generic ("Other set genes",
  "Other genes") — repeating the full name per item pushes the row past
  the canvas edge and the rightmost item renders clipped. After drawing,
  measure the legend bbox and step the font down until it fits inside the
  canvas (fail hard if it never does); text outside the canvas is a
  delivery blocker, not a cosmetic issue.

- **Labels carry entity identity only, never provenance.** Show the
  entity name plus a short family/parenthetical when it aids scanning
  ("E2F1 (E2F)", "Granulosa cell"); strip tool-native source suffixes
  ("E2F1(E2F)/Hela-E2F1-ChIP-Seq(GSE22478)/Homer" -> parse at the first
  '/', add a space before the paren). Experiment/database attribution
belongs in the methods doc, not on the axis — the user asks "来自于
哪里没必要展示" when it appears. Carve-out: a computed-statistic axis
  carries its FORMULA with control-first operands
  ("log2(mean_youth / mean_aged), Hia5-m6A per aligned Mb") — "如何计算"
  must be visible on the axis; only a redundant name + "=" prefix gets
  dropped ("符号完全没必要"). That carve-out overrides the
  method-clause-to-caption rule below for such axes.
- **Comparison figures label GROUPS, not sample IDs.** When a figure
  compares experimental groups, axes and legends carry the design-level
  group name (youth/aged, control/experimental) — never internal sample
  IDs (sequencing-delivery names). One sample per group → bare group
  name; several samples per group → "group:sample". Data TSVs keep the
  sample ID column for traceability; the rename is figure-only (wire it
  as a display-map knob group→samples, do NOT rename the pipeline's
  sample keys).
- **Never truncate labels with ".." or ellipses.** A chopped label hides
  its identity and gets questioned. If labels do not fit: widen the
  canvas, increase inter-panel spacing (wspace), shrink the font, or
  wrap to two lines. In tight grids keep only the identity core on the
  axis and move the denominator/method clause to the caption/图注 —
  oversized y-axis titles crowding a multi-panel grid get rejected.
- **Tick-label side is uniform across panels: each panel's y labels sit
  on its own left side (x labels at the bottom).** When a panel's labels
  collide with the neighboring panel, fix with figsize + wspace — never
  flip one panel's ticks to the opposite side (tick_right / tick_top):
  asymmetric placement reads as missing labels and breaks the scan
  pattern ("为什么不统一放在左边", right-side labels reported invisible).
- **One statistical term per figure series: adjusted-p axes read
  `-log10(padj)`** — never "adjusted p", "adj.P", or "q-value" as a
  synonym on a padj axis. Mixed vocabularies across sibling figures get
  flagged ("还是统一一下"); if a pipeline figure deviates (gsea.r uses
  "adj.P"), fix the outlier or raise it as a pipeline change — never
  introduce a third variant in the custom figure.
- **A statistical verdict must be visible in the panel it governs.** When
  a panel's message is "significant" or "not significant", annotate the
  actual statistic in-panel (e.g. `NES = 1.087, padj = 0.999` on an ES
  panel). A clean enrichment curve with no statistic reads as "enriched"
  to every viewer — the caption cannot rescue a figure whose visual
  grammar contradicts its claim.
- **Every `n=` in a title/panel label names WHAT is counted** ("ends >=1kb,
  n=19" vs "anchored ends, n=31 incl. <1kb"). Bare counts on panels with
  different subsets draw "what do these numbers mean" questions — the label
  must carry the subset definition, not just the number.
- Verify delivered figures with vision_analyze: every panel's labels
  visible, untruncated, unclipped, and not touching the neighbor panel.
- **Name in-figure elements as the figure shows them (2026-11-30).**
  When a caption or prose refers to a sub-element INSIDE the figure
  (legend items, module/gene-set names, group names), use the exact
  label as rendered — never a custom, translated, or internal name.
  A caption saying "七个功能模块" over a heatmap showing nine rows with
  English module names is a figure-text mismatch a reviewer catches
  immediately. If figure and prose disagree on a COUNT or NAME, resolve
  the underlying definition first (the row count is data, not styling),
  then fix both sides to one canonical naming.
- **Text annotations carry no background box (2026-12-02)**: median/stat
  labels are plain text — a white bbox behind them gets rejected ("文字为什么搞了一个白底…太丑了"). Keep reference markers subtle (thin short
  gray dashes, lw≈0.9) and place reference-line labels at the line's END
  in empty space ("可以放到右边"), never over a data shape.
- **Two-row x tick labels need a geometry probe (2026-12-02)**: adjacent
  multi-line tick labels collide HORIZONTALLY and vision_analyze reports
  "no overlap" anyway. After drawing, bbox-compare every text pair
  (get_window_extent via canvas renderer) and print overlaps before
  delivering; widen figsize/shrink font until the probe reports 0.
- **Missing values are never drawn (user rule 2026-11-28)**: a gene/point
  whose plotted statistic is absent (e.g. padj=NA after DESeq2 independent
  filtering) must be SKIPPED — never repositioned from a substitute
  statistic (pval on a padj axis, fallback constants). Fabricating a
  position equals data falsification; the label would land in a
  misleadingly "significant" region (2026-11-28: `min(p, 1e-300)` instead
  of `max` pinned every NA-padj gene at y=300, the plot's fake zenith).
  Non-significant genes WITH real values stay labeled at their true
  positions — that is honest. A true ZERO on a log axis has no drawable
  position either: annotate '0' at that category's level near the axis
  floor — never substitute a floor constant/pseudocount as its plotted
  position (same falsification, on an axis where every position reads as
a magnitude).
- **Legend handles reproduce the data mark exactly (2026-12-02).** Build
  legend entries from empty scatter proxies carrying the same size, fill,
  edge and linestyle kwargs as the data call — Line2D circle handles
  cannot render dashed marker edges or match scatter sizes, and a legend
  whose shapes differ from the plotted marks gets rejected ("图例和形状对不上").
  Legend entry labels carry identity only: drop parentheticals that
  restate group/axis definitions already on the figure — a `(A: …, B: …)`
  qualifier gets flagged as redundant.
- **Group/category names go in the outer left margin (2026-12-02).** On
  row-based plots (forest, dot, heatmap), row-group or program names sit
  left of the y tick labels as a right-aligned column, vertically centered
  on each block — never inside the plotting area where they compete with
  data ("不应该放在y轴左边吗").
