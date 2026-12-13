# Fiber-seq co-actuation analysis (same-fiber co-firing of element pairs)

Statistical design for pairwise co-actuation on single molecules, and the
pitfalls that make naive implementations report artifacts. Applies to any
"do these two regulatory elements fire together on the same fiber" analysis.

## Data model (match the pipeline module's semantics exactly)

- A fiber COVERS a region if any msp or nuc record overlaps it; a fiber
  FIRES a region if any fire record overlaps it.
- Validate a rebuilt fiber x unit matrix against the existing module's pair
  table on a small region BEFORE any genome-wide run: per-pair
  (n_covering, n_fire1, n_fire2, n_both) and p-values must match row by row.
- Pitfall: fire records are not all point-like — records of hundreds of bp
  span several adjacent units and fire every one they overlap. An
  assumed-point-record builder undercounts firing silently (looks plausible).

## Pair testing design

- Units = peaks merged at gap <= 1 kb BEFORE pair testing. Adjacent-peak
  pairs are one accessible domain split by the peak caller, not element
element coupling; unmerged they dominate the significant list.
- Enumerate ALL same-chromosome pairs within the gap limit with a window
  join. NEVER use a nested loop with a max-pairs cap: the cap truncates in
  FILE order, so only a prefix of chromosomes gets tested and the summary
  still reports "genome-wide". After enumeration, assert per-chromosome
  coverage of tested pairs against the eligible-pair count.
- Null model: the independence expectation (p1*p2, Fisher one-sided
  greater) saturates at the co-fire ceiling (mean co-fire ~0.9 in open
  chromatin) and is nearly powerless. Primary null = CMH signed-z
  stratified by per-fiber global firing-count bins (fiber-activity
  confound: active fibers co-fire any pair). Report the effect size
  (observed minus expected co-fire fraction) BESIDE q — the typical real
  signal is a small diff with a perfectly nested firing pattern.
- Classify significant pairs by firing-set structure: all-or-none
  (identical firing fibers) / nested (one set contained) / partial overlap.
  All-or-none + nested = domain-level switching; partial = true coupling.
- Unit-level hotspots: Simes combination of partner p-values per unit,
  BH over units; clusters = single-linkage over significant pairs.
- Physical limit: only fibers SPANNING both intervals are observable, so
  pairs beyond fiber length (~20-50 kb) have zero power. Never present
  single-molecule co-actuation as evidence for long-range regulation.

## Mandatory mapping-quality vetting before reporting any repeat-locus signal

- For every significant pair, collect reads covering BOTH intervals (skip
  unmapped/secondary/supplementary). If the MAPQ median < 20, EXCLUDE the
  pair. Tandem repeats (rDNA arrays) and segmental duplications produce
  co-fire "signals" built entirely from MAPQ~1 multi-mappers whose
  placement inside the repeat is arbitrary.
- Anchoring check: fraction of spanning reads extending into unique
  flanking sequence outside the repeat block. 0% anchoring + MAPQ median 1
  = artifact; a normal hotspot's spanning reads are MAPQ 60.
- Baselines to report alongside: genome-background MAPQ median (expect
  ~60), a known single-copy control locus.
- Excluded pairs leave the figures and conclusions entirely; keep them in
  the companion TSV with the vetting status for audit.

## Module discovery (topic models) — honest limits

- LDA on fibers-as-documents gives each doc 2-3 terms (fiber span), so it
  recovers LOCAL spatial domains only, never genome-wide co-actuation
  modules. Either aggregate fibers first (clusters/haplotypes) or report
  the domain-level result without a "modules" claim.

## Deliverables

- Pair table carrying BOTH nulls (independence + adjusted), unit scan,
  hotspot clusters, per-pair MAPQ vetting TSVs; figures plus a same-dir
  README with statistical definitions (test universe, strata, exclusion
  rules) — every figure statistic gets interrogated in this project.
- IMPLEMENTED (2026-12): this design is the fiberseq coactuation module
  engine (`modules/fiberseq/bin/coactuation.py`, subtool
  `modules/fiberseq/coactuation/`, stats口径 in its README) — do not
  re-implement it as a standalone script.
