# Fiber-seq data semantics for figure work

Domain note for drawing Fiber-seq fiber/track figures (Ma/Aq tags, FIRE).
Verified against the molecular-annotation crate spec, the FIRE pipeline
docs, and `ft pileup` output.

## Molecular annotation tags

- `Ma:Z` holds per-read feature sections: `nuc.:start-len,...` (nucleosome
  footprints), `msp.:...` (methylation-sensitive patches = accessible DNA),
  `fire.Q:...` (FIRE calls). Coordinates are read-space `start-len` pairs.
- The letter after the type name (`.Q`, `+P`, `+PQQP`) is the QUALITY SPEC
  (P = phred, Q = linear), not a value. Per-call qualities live in the
  `Aq` B-array, grouped per annotation in Ma-string order (in fibertools
  output only `fire` carries qualities, so `len(Aq)` == number of fire
  blocks — verify this 1:1 before pairing them).
- `Aq` = precision×255 (uint8). For the FIRE pipeline: q = 1 − Aq/255.
  The pipeline caps precision at 0.99 (→ u8 252), so Aq≥252 is the q≤0.01
  tier. Tier colors by q: orange 0.05<q≤0.10, bright red 0.01<q≤0.05,
  dark red-brown q≤0.01.
- MM/ML carry base modifications: `A+a`/`T-a` = m6A (both strands),
  `C+m`/`G-m` = 5mC, `C+h`/`G-h` = 5hmC. Decide explicitly whether a
  "m5CpG" track pools 5hmC; label it accordingly.

## MSP / nucleosome / FIRE

- MSP = DNA not covered by a nucleosome footprint (fibertools-rs
  `predict-m6a` + `add-nucleosome`, min nucleosome 75 bp). Nucleosomes and
  MSPs tile each molecule.
- FIRE elements (github.com/fiberseq/FIRE) = MSPs classified as regulatory
  by semi-supervised ML (Mokapot + XGBoost). Each carries a PRECISION;
  MSPs below 0.90 precision are "linker" regions; precision caps at 0.99.
- FIRE score track: S_g = −(50/C_g)·Σ log10(q_i) over FIRE elements
  overlapping base g (C_g = fiber coverage there); 0–100 scale, −1 when
  fewer than 3 FIREs overlap. `ft pileup`'s `score` column is exactly this
  (−1 convention included) — use it to cross-validate any recomputation.
- `ft pileup` also emits per-base `nuc_coverage` / `msp_coverage` /
  `fire_coverage` — the three element coverages (fire ⊆ msp).

## Fig 2H drawing convention (Peter et al., Cell Rep Methods 2024, 100911)

UCSC browser screenshots; per molecule:

- black line segments = nucleosomes ('n', the visible line between blocks);
- purple rectangles ('L') = linker DNA = non-FIRE MSP sub-intervals
  (an MSP block is split at its inner fire sub-intervals);
- orange / bright red / dark red-brown rectangles = FIRE MSPs ('RE'/'P')
  by q tier as above;
- aggregate tracks: brown DISCRETE m5CpG spikes (jasmine 5mC calls),
  black FIRE score blocks (true step shape — the paper's sloped silhouettes
  come from its data's per-base variation, not a drawing style), fiber
  coverage as an OPAQUE stack of element coverages (grey = nucleosome,
  purple = linker, red = FIRE; pure colors with ~1 px boundaries, not
  alpha blends);
- each fiber stack: square bracket at left + pale-green rounded label box
  ("sample / Single Fibers");
- zoom design (pixel-measured geometry): a light-grey key-region shadow
  band (~1/3 of the zoomed width, here 118 px vs a 353 px box) crosses ALL
  tracks; the representative molecule's row carries a light-blue box
  covering exactly the zoomed interval (box width == zoom content width;
  content is the box at ~3.5x); two dashed lines run from the shadow's two
  endpoints to the zoom panel's two ends; the shadow continues inside the
  zoom panel at the scaled ratio (~3.4x); the zoom shows that molecule's
  real calls with n/L/RE letters and a 150 bp bar ≈ 4–7% of the zoom
  width; the zoom panel sits asymmetrically with the shadow ~1/3 from its
  left;
- no coordinate axes anywhere; loci given as headers/scale bars.
