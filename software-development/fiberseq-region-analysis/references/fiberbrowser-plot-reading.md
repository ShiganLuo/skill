# Reading fiberbrowser plots

fiberbrowser (`modules/fiberbrowser/bin/fiberbrowser.py`) renders a locus
from per-sample `*.fiberseq.fire.sorted.bam` into
`<outdir>/<locus>__{plain,zoom}.{png,svg}` plus the run script
`fiberbrowser.sh` (authoritative locus, samples, groups, params).

## Legend tokens

- `L` linker DNA (MSP) — purple blocks: nuclease-accessible linker between
  nucleosomes.
- `MSP FIRE q>0.05` orange / `MSP FIRE 0.01<q<=0.05` red /
  `MSP FIRE q<=0.01 (RE/P)` dark brown. FIRE = Fiber-seq Inferred
  Regulatory Element; RE/P = repeat-element/promoter-like (q<=0.01 calls
  inside repeats).

## Track order (top to bottom)

1. m5CpG per sample — CpG methylation density, the only NATIVE methylation
   channel. (The assay's 6mA is the Hia5-deposited accessibility footprint
   over open chromatin, summarized here as MSP/nuc/FIRE — an enzymatic
   accessibility mark, not a DNA modification and not noise.)
2. FIRE score per sample — positions of significant FIRE elements.
3. coverage per sample — read depth, gray with legend-colored overlays. A
   coverage collapse to ~0 across a span (annotated `deletion <size>`) is a
   structural deletion in that sample, not missing data.
4. Single Fibers per sample — one line per DNA molecule; per-fiber blocks
   show molecule-to-molecule heterogeneity (only a subset of fibers carry
   FIRE/RE blocks). Only up to `--max-fibers` are drawn per sample: a thin
   or ragged fiber row is sampling, not a coverage gap or deletion — never
   infer variant presence/absence from this row (verify at read level,
   SKILL.md "Candidate-locus fiberbrowser runs"). Fiber lines break only
   at CIGAR D/N ops and read ends — an insertion never breaks a line (I
   consumes no reference), so a vertical break column shared by all fibers
   is a deletion/alignment gap, not an insertion. Zero-coverage spans
   <500 bp carry no `deletion` annotation (the label threshold) and show
   only as fiber breaks + a coverage notch.
5. gene track (when `--gtf` was passed) — exon boxes on a strand-arrowed
   backbone, one stacked row per gene model; the zoom's grey key shadow
   extends across this row.
6. `zoom` variant only — one sample's fiber structure at a ~150 bp scale
   bar with `n` (nucleosome/neutral), `RE`, `L` annotations, one label per
   structure type. The row is empty if the zoom anchor falls inside a
   coverage gap (see SKILL.md zoom pitfall; the tool warns on zero-coverage
   anchors).

## Interpretation checklist for "这张图说明了什么"

Cover four axes and name them explicitly: (1) group epigenetic diff
(e.g. aged hyper-m5CpG across a repeat vs youth only at the edges),
(2) structural variant (coverage gap + deletion label), (3) FIRE/RE/P
distribution and q-value class, (4) single-fiber heterogeneity. The title
`NAME (chr:start-end)` names the RepeatMasker element the locus was built
from — FIRE inside it are repeat-derived regulatory elements, not gene
promoters; check gene context separately (see SKILL.md "Locus questions").
