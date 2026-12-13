---
name: figure-making
description: Use when plotting any figure. Spec load + self-review gate.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [figures, matplotlib, plotting, verification]
    related_skills: [scientific-figures, figure-labels, visual-render-verification, matplotlib-significance-brackets]
---

# Figure Making — Entry Gate

Hard gate for every figure/plot/chart task. The full spec lives in
`scientific-figures` (house spec) and `figure-labels` (axis/legend labels);
this skill forces the load order and the review loop. Violations already
rejected once by the user: Chinese on the figure face ("为什么要用中文"),
unreviewed delivery ("不自己审查一下再交付吗").

## When to Use

- Creating, restyling, or delivering ANY data figure (matplotlib or other
  plotting code) for this user — analysis output, slides, thesis.
- Loading it is step zero of a figure task, before writing plotting code.
- NOT for diagrams/HTML art (architecture-diagram, diagramming) or
  published-paper reproduction (paper-figure-reproduction).

## Before writing any plotting code

1. Load `scientific-figures` and `figure-labels` FIRST and follow them.
   Skipping the load is the whole failure mode — the rules exist; the miss
   is shipping without reading them.
2. Look at one EXISTING figure in the target output tree (vision_analyze):
   language, statistic vocabulary, label placement. A custom figure
   inherits the series' conventions; only the arrangement may be new.
3. Interpreter: `/home/luosg/miniforge3/bin/python` with `env -u PYTHONPATH`
   (default python3 lacks matplotlib).

## Figure-face rules (violations = rejected)

- In-figure text is English only: axis/tick labels, legends, annotations,
  verdict words. Chinese stays in the companion README/caption.
- No in-figure titles; no footnote/scope prose (n=1 caveats, method
  clauses → README). Data annotations (values, p, ns, counts) stay in the
  panel they govern. Panel identity = bare bold A/B/C top-left.
- Biological states as full words (youth, aged, middle age, ovariectomy,
  ovarian transplantation); statistic tokens (padj, log2FC, NES) verbatim;
  recurring stat prose uses scientific-figures' figure-text-vocabulary
  renderings (Wilcoxon signed-rank test, mean ± SD, ns).
- Axes/legends carry group names, never sample IDs (TSV keeps IDs).
- Group-order expressions list the CONTROL first — "youth vs aged",
  "youth → aged" — matching the house control-vs-experimental rule
  ("对照放在实验前面"). Keep the established numeric direction (transition
  end/start, e.g. fold change = mean_aged/mean_youth) and define it in the
  README; never flip established statistics, and never relabel a value
  with a quotient it does not equal.
- An axis label carries the computation FORMULA with control-first operand
  order ("log2(mean_youth / mean_aged), Hia5-m6A per aligned Mb") — the
  formula is the "如何计算" explanation; the redundant prefix
  "log2FC (youth vs aged) =" is rejected as verbose ("符号完全没必要") and
  must be removed WHOLE — deleting an adjacent segment instead draws
  "我让你去除的是…". House log2FC sign: control first, positive = higher
  in control.
- A legend entry that bundles measurement + role in jargon ("m5CpG
  negative control") gets "什么意思" — name what it controls FOR:
  "m5CpG log2FC — control for depth artifact". Workflow jargon is worse
  ("enters conclusion"/"excluded" → "excluded是什么呢"): entries say
  reliable/unreliable measurement in plain words. A stated expectation in
  a label ("stays ≈ 0") invites "why" — rationale lives in the README.
  When the user asks what a control marker is FOR, answer the
  counterfactual, not the definition: same computation on a channel that
  should not move → the artifact would move both together → observed ≈ 0
  proves the main signal real; name the noise exceptions. A
  definition-only answer gets the question again.
- Labels never truncated or ellipsized: wrap to two lines, widen the
  canvas, or move the method clause to the README.
- Missing values are never drawn; n.s. values still print their number.

## Self-review gate (mandatory before delivery)

Layer 1 — structure, inside the plotting script, runs on every render:
- pairwise text-bbox overlap probe over ax.texts + fig.texts + tick labels
  + axis labels + legend texts (use unbound Text.get_window_extent for
  Annotation objects — the bound extent unions the leader arrow);
- off-canvas check: every text bbox inside fig.bbox with a ≥3px inset —
  a bbox edge at exactly the canvas boundary passes `<=` while visibly
  touching the edge;
- crowding check for stacked text zones (tick labels → axis label →
  legend): measure the vertical gap and keep real separation (~30px at
  150 dpi) — overlap probes stay clean at 20px while the user calls it
  "挨得太近";
- legend placement check: a legend must not intersect the OTHER axes'
  boxes or another legend; a legend inside its own panel is legal only
  when zero data marks fall inside its box (emptiest-pocket rule);
- assert source-table row counts before plotting; drawn strings are
  computed from the table, never hand-typed.

Layer 2 — appearance:
- whole-image vision_analyze only NOMINATES; full-resolution zone crops
  decide — one crop per risk zone (table/point body, legend band, canvas
  edges), each question allowing "no overlap" as an answer;
- transcribe at least one row/point-set per panel and diff against the
  source TSV; a transcription containing text not in the artifact is void
  — re-crop, never trust a second-hand reading.

Fix → re-render → re-run BOTH layers (layout shifts break clean passes).

## Delivery package

- PNG + stats TSV + README (statistic definitions, operationalization with
  literature basis, number provenance) + scripts/ subdir, in the pipeline
  output tree; no version suffix on the PNG; superseded PNGs don't linger.
- README refers to figure elements by their RENDERED labels.
- Report what changed and what both layers checked — the user is not QA.

## Pitfalls

- English strings are wider than the Chinese they replace: the overlap
  probe that passed before a language change says nothing after it.
- A verdict string wider than its column silently collides with the last
  data column — wrap the verdict, don't shrink the fonts.
- Long category labels (e.g. "random 5 kb windows (control)") overflow the
  canvas left edge with no error; the off-canvas probe is the gate.
- A single-row legend wider than its panel clips at the canvas edge while
  every overlap check stays clean; the off-canvas probe catches it — or
  wrap to ncol=3 under the panel's x-axis.
- Scatter panels carry NO per-point text annotations and NO reference-line
  text labels (user: "散点的标注不需要", "0 (no change) 不需要你标注");
  the legend explains each marker, the numbers live in the companion
  TSV/README. If annotations are ever needed on another chart type, a
  fixed column only fits one-sided data — anchor each to its own row's
  outermost marker, extending AWAY from the reference line.
- Mixed coordinate systems silently misalign: rects drawn in axes-fraction
  x (get_yaxis_transform) while cell texts use data x on a non-unit xlim
  shift every label off its box center, and an overlap-only probe stays
  clean. Unify one transform per panel (or set xlim 0..1) and probe
  CONTAINMENT (text bbox centered in its rect, ±3 px), not just overlaps —
  vision also reports "centered" for visibly offset text, so the geometry
  probe is the only reliable gate.