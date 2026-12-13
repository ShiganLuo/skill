# gsea.r / gseapy reference GSEA figure style

Element checklist for the left-hand GSEA stack (and standalone GSEA
figures), matching `modules/function/bin/gsea.r`
`plot_enrichment_gseapy_style` output. Shared x = gene rank, high to low.

1. **ES panel** (tall): running enrichment-score curve in `#D62728`,
   dashed grey zero line (`#666666`), dotted grey vertical line at the ES
   peak (`#7F7F7F`), y label "Enrichment score". Stats annotation inside
   the axes in the corner the curve leaves EMPTY — the reference's
   top-left works only for a negative ES peak (curve dips right); for a
   positive peak the rising curve crowds the top-left, so put it
   top-right (and vice versa). Text: `NES = <3 decimals>, padj =
   <signif 3>`, values read from the fgsea result table at plot time
   (never hand-typed). No ES value label, no panel title. Programmatically
   verify the annotation never covers the ES curve (count curve points
   inside the annotation bbox; must be 0).
2. **Barcode panel** (short, shared x, no ticks/labels): one uniform
   black vertical line per set member, full panel height. No per-hit
   recoloring, no gene names.
3. **Gradient bar** (thin, shared x): horizontal red (`#D73027`) → grey →
   blue (`#4575B4`) strip, red at the positive/left end.
4. **Rank metric panel** (shared x, shows ticks): area filled with the
   same red-grey-blue diverging map by value sign and magnitude
   (ggplot `scale_fill_gradient2`, midpoint 0; matplotlib: vertical
   LineCollection colored through a `TwoSlopeNorm`), zero line, y label
   "Rank metric", x label "Rank in ordered dataset". Corner marks:
   red "Positive" bottom-left, blue "Negative" bottom-right.
5. Figure-level legend only (house spec); companion panels (e.g. a
   volcano) reuse the same legend categories.

matplotlib notes: ggplot numbered greys ("grey40") are invalid colors —
use hex; 15k vertical LineCollection segments render fine at dpi=300.
