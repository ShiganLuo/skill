# Co-actuation reanalysis: complete scan + confound-controlled null

When conclusions must cover the whole genome, or the independence null is
saturated (mean co-fire fraction ~0.93 makes Fisher powerless), redo the
analysis with this stack instead of leaning on stock `coactuation.py` output.
Validated implementations live in the output tree
`fiberseq_analysis/coactuation_reanalysis/scripts/`:
`build_fiber_unit_matrices.py`, `route_a_coactuation.py`,
`check_pair_mapq.py`, `enrich_hotspot_go.py`.

## Procedure (order matters)

1. **Regression-validate the matrix builder against legacy output first.**
   Rebuild with `--merge-gap 0`, pick legacy pairs whose peaks stay 1:1, and
   require per-pair (n_covering, n_fire1, n_fire2, n_both) AND Fisher p to
   match the legacy table exactly before any full run. Fire records range
   1 bp to >1 kb: a record overlapping several units fires ALL of them — a
   first-hit-only builder silently undercounts fire edges while coverage
   still matches, which hides the bug in partial checks. WHY: overlapping
   record semantics are the only thing the matrices carry forward; a wrong
   builder poisons every downstream statistic without failing visibly.
2. **Smoke-test on sliced inputs.** `zcat FILE | head -n N` gives a fast
   region slice of a sorted BED (pipe breaks early); validate counts on it
   before streaming 20+ GB gz (one pass per msp/nuc/fire file, ~30 min per
   sample; growable `array('I')` edge buffers → CSR npz keep RAM < 1 GB).
3. **Merge peaks into units (gap ≤ 1 kb) before pairing.** Adjacent-peak
   pairs are one accessible domain split by the peak caller; merging
   removes them from the test universe instead of letting them dominate
   the significant list.
4. **Enumerate ALL pairs by window join** (same chrom, gap ≤ max distance,
   e.g. 50 kb), no pair cap. A cap-hit log line means truncation (see the
   coverage-audit rule in the SKILL).
5. **Test two nulls.** Primary: Cochran-Mantel-Haenszel signed-z over
   strata of per-fiber FIRE count (bins 0 / 1–2 / 3–9 / 10–29 / 30–99 /
   ≥100) — controls the fiber-activity confound (globally active fibers
   co-fire any pair more often). Secondary: one-sided Fisher independence
   (legacy口径), for comparability. Unit-level hotspot scan: Simes combine
   each unit's partner p-values, BH over units; hotspot clusters by
   single-linkage of significant pairs.
6. **Interpret as nested firing sets, not effect sizes.** Vetted significant
   pairs show all-or-none structure: every spanning fiber fires both units
   or neither (bidirectional nesting), or one fired set contains the other.
   diff values are small (0.02–0.05) because of the ceiling; the signal is
   the exact nesting itself, i.e. domain-level on/off switching at 1–10 kb.
7. **MAPQ vetting gate before delivering any pair** (see SKILL pitfalls).

## Calibration notes (do not misread)

- Small-count tests are discrete: p-value histograms are spiky and
  non-uniform under the null. Judge calibration by the fraction below fixed
  thresholds (a correct conservative test shows far fewer p<0.05 than 5%),
  not by histogram shape or lambda_GC (undefined when most p=1).
- The CMH null assumes within-stratum fiber exchangeability; report diff
  alongside q and state the assumption in the deliverable README.

## MAPQ vetting procedure

For each significant pair, fetch reads spanning BOTH unit intervals
(skip unmapped/secondary/supplementary), and record MAPQ median, fraction
≥20, and whether any read extends past a repeat block into unique flank.
Exclude the pair when MAPQ median < 20. In tandem-repeat loci (rDNA arrays,
segmental duplications) expect MAPQ median ~1 and 0% flank anchoring — such
signals are indistinguishable from multi-mapping artifacts and go to the
excluded list, never to figures or conclusions. Compare against baselines:
genome background and ordinary hotspots should be MAPQ 60 with reads
extending beyond the queried window. Vet EVERY delivered pair, not only
those in annotated repeats — low-mappability blocks outside known repeats
catch the same failure. Keep an excluded-pairs table for audit and show
excluded loci as hollow markers if the figure benefits from the contrast.

## Method limits: no global modules from topic models on fibers

LDA/topic models over a fiber x unit binary matrix (fibers as documents)
discover only LOCAL spatial clusters plus diffuse mixing: a fiber spans
15–20 kb, so its "document" is spatially local by construction and long-
range co-actuation is unobservable on single molecules regardless of
method (train perplexity in the tens of thousands is the tell). Treat
this as the physical information boundary of the assay — module-level
co-actuation needs aggregated units (fiber clusters/haplotypes) or
population assays (Hi-C), not a different topic-model hyperparameter.

## Downstream: GO enrichment of hotspot-proximal genes

Query set = protein-coding genes within 10 kb of vetted pairs (exactly the
set drawn in the figure); universe = protein-coding genes within 10 kb of
ALL units in tested pairs. Annotation via NCBI gene2go keyed by the GTF's
GeneID. Full recipe: gene-set-enrichment skill, `references/ora-custom-universe.md`.
