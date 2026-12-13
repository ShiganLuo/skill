---
name: genomic-window-enrichment
description: Use when testing motif enrichment over genomic windows.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [bioinformatics, motifs, enrichment, genomics]
    related_skills: [figure-labels, reproducible-scripts-in-output]
---

# Genomic Window Motif Enrichment

Enrichment analysis of sequence features (structural motifs, TF PWMs,
k-mers) at genomic coordinates vs background windows — the workflow,
background design, and confound gates that keep the conclusions honest.

## When to Use

Breakpoint/peak/region sequence analysis: "what motifs are enriched at
these positions vs background, and what mechanism does that imply".

## Procedure

1. **Cluster near-duplicate coordinates first** (merge within the
   caller's CI window, e.g. 500 bp) — merged SV calls carry coordinate
   jitter and double-counting inflates enrichment significance.
2. Extract fixed windows (e.g. ±250 bp) from the reference FASTA via
   the `.fai` index (seek-based reader; no pysam needed). Drop windows
   clipped below ~60% at chromosome ends.
3. **Draw TWO background sets**, K per input position, positions >=10 kb
   from any input coordinate:
   - uniform per chromosome (total enrichment view);
   - matched: same categorical context (in-TE vs non-TE, peak class)
     AND GC within ±5 pp of the window (residual view).
   Report enrichment vs BOTH: uniform OR = total effect, matched OR =
   signal beyond composition/context.
4. Test features at window level (presence -> Fisher + BH-FDR):
   structural motifs by regex/seed-extension scans (G4, L1 EN consensus,
   Z-DNA, inverted/direct repeats, homopolymer/tandem runs), TF PWMs by
   log-odds scan both strands (hit = best score >= 0.8 x max_score),
   canonical (strand-merged) k-mers by count-level Fisher.
5. **Confound gate (mandatory): re-run the headline enrichments INSIDE
   strata of the categorical context (e.g. TE class LTR/LINE/nonTE).** A
   matched background controls context membership but NOT category
   identity — if input windows are 25% ERV-LTR and background 12%, any
   LTR-consensus motif fakes enrichment. A signal that survives within
   strata is real; deliver the strata table + its script alongside the
   headline results.
6. Motif -> mechanism mapping is comparative: presence/absence per
   mechanism class (homology-based vs blunt vs microhomology), plus
   explicit negative results (tested and NOT enriched) to close
   alternative mechanisms.

## Tools

- HOMER via `apptainer exec --bind <data root> homer.sif findMotifs.pl
  <regions.fa> fasta <outdir> -bg <background.fa> -len 6,8,10` for de
  novo + known-motif enrichment (custom FASTA mode needs no genome; the
  bind is NOT automatic — omit it and outputs land in an invisible dir).
- HOMER `.motif` files parse as: header `>consensus<TAB>name...`, then
  rows of 4 floats (A C G T). Snapshot the handful of matrices used into
  the output dir so the run is self-contained.
- Junction microhomology for BND/TRA events: four join geometries from
  the ALT bracket form (t[p[ / t]p] / ]p]t / [p[t); merged multi-sample
  VCFs (SURVIVOR) deterministically rewrite STRANDS/ALT — recover the
  true form from per-sample BND records (±200 bp coordinate match) and
  compare observed microhomology against matched background position
  pairs.

## Pitfalls

- Window features and TF hit vectors must be PERSISTED per window (with
  TE/context class columns) — aggregate-only tables make the strata
  confound check impossible to reproduce from delivered outputs.
- Rejection sampling for GC-matched backgrounds: cap attempts, keep the
  best-effort candidate, and exclusion-radius checks need per-chrom
  sorted lists + bisect (the naive O(n) scan dominates runtime).
- Log-odds PWM scans must vectorize over the window axis (per-position
  numpy slice additions); a scalar loop over 6k windows x 10 motifs is
  minutes instead of seconds.
