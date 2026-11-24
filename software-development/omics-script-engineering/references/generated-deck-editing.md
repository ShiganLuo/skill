# Generated deck/report and reference-figure editing

Moved verbatim from SKILL.md Pitfalls (topical depth; load when a
deck/report/figure edit task appears).

- Updating a GENERATED report or deck (PPTX/HTML) that a generator script
  produced: edit the generator's sources and conclusions, then regenerate —
  never hand-edit the binary artifact with a library when a generator
  exists; hand edits are wiped by the next regeneration and lose
  reproducibility. EXCEPTION: a generator whose input paths point at a
  DIFFERENT project's results tree (a copied/adapted script) does not
  reproduce this artifact at all — direct library edits to the artifact are
  then the correct, scoped path (and rewiring the generator is separate
  work, done only if asked). Find the generator beside the deliverable
  (e.g. generate_report.py next to the deck) or in the producing pipeline.
  Keep the edit scoped to what the user named (e.g. "swap images + fix
  conclusions" — do not restructure); verify swapped embedded content by
  byte-comparing (md5) the artifact's embedded files against the source
  files, and check old values are GONE from text and new values present — a
  deck that regenerated cleanly can still carry stale numbers if the
  generator reads old data paths. And count what EMBEDDED: an embedder that
  silently skips missing figure files (`if os.path.isfile(...)` guard)
  yields a plausible-but-incomplete deck — assert per-slide artifact COUNTS
  against the script's intent and the current source files, not just
  byte-compare the files that made it in. Same-source rule for figures vs
  cited numbers: when a figure is regenerated from a newer or different
  analysis than the bullets beside it, re-source those bullets' numbers to
  the figure's analysis (leave bullets citing OTHER analyses' metrics
  alone) — a fresh figure beside old-analysis numbers reads as a
  self-contradicting slide. For "update the deck to the latest results",
  disambiguate FIRST which layers are actually stale: re-derive each cited
  number from the candidate result trees under the plausible filters
  (significance flag vs padj vs |lfc| cuts, gene-only vs all features) and
  keep whichever numbers already match byte-exact — only the mismatching
  layer gets rewritten. When N slides share ONE figure while the data is
  per-unit (per comparison/tissue), generate per-unit figures in the
  generator from the per-unit outputs (dedupe each feature across units by
  max |effect|, top-N up/down diverging bars) and replicate the replaced
  figure's visual style (view it first — colors, ordering, fonts), then
  assert the embedded images across those slides are pairwise md5-DISTINCT:
  a clean regeneration happily re-embeds the one shared summary image.
  Deck-audit CLIs usually return different shapes for text/structure vs
  image-export modes (the export is a file manifest, not the slide
  structure) — run the two modes as separate invocations. Deck-edit CLIs
  may accept only ONE occurrence of a flag per invocation (a repeated
  --swap-image silently keeps only the LAST one and still reports success)
  — run one invocation per item and count the verified swaps against the
  intended list before reporting done.
- Rebuilding figures from a REFERENCE figure set (a deck, paper, or older
  report the user names as the model): export every reference figure and
  `vision_analyze` each one BEFORE rebuilding — titles and slide text
  mislead about what is actually plotted (axes, annotation semantics, dual
  metrics, marker encodings), and substituting a different chart type for
  the original reads as an evasive placeholder and gets rejected. Replicate
  chart type and annotation semantics exactly (heatmap cell values +
  colorbar label, per-sample dual-metric bars, dot size vs color
  encodings), reproduce the reference's slide structure one-for-one (never
  merge or recombine reference slides), and confirm the reference→target
  slide mapping explicitly — offset mappings (target N = reference N+1)
  are common. When a METRIC DEFINITION is ambiguous ("fold-change vs
  global mean", "log2FC vs siblings"), ask ONE compact question with
  lettered options per item — this user answers in compact tokens like
  `1b 2b` — never implement a guessed default.
- Structural slide surgery (remove + add slides) on an existing deck via
  python-pptx can corrupt the package: a sldIdLst-only removal leaves the
  part behind and a later add_slide collides into duplicate zip part names
  (recovery is a backup restore). Prefer in-place slide rebuilds (drop the
  slide's shapes, re-add the new ones) and keep a `.bak` copy of the deck
  before any structural edit.
