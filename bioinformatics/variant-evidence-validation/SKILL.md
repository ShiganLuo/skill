---
name: variant-evidence-validation
description: "Use when judging candidate variant/gap calls in long reads."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [bioinformatics, long-read, sv, evidence, validation]
    related_skills: [bioinformatics-coverage-analysis, model-cost-pinning, figure-making]
---

# Variant Evidence Validation

Judge whether candidate calls from long-read data (coverage gaps, SV, MEI,
satellite array length/CNV candidates) can bear scientific claims, and ship
the evidence-tiered verdict with tables + companion README. The user will
challenge evidence strength ("这能作为科学支持吗") — the deliverable is the
honest tier and the confound list, not an upgrade.

## When to Use

- User asks whether candidate calls can support a claim ("能不能作为科学
  支持/证据"), or says "做一下" on a validation plan for them.
- Upgrading or downgrading candidate gap/SV/MEI/satellite-CNV lists before
  they enter a thesis results section or a resource table.
- Building evidence-tiered summaries and companion methods READMEs for such
  candidates.
- NOT for scRNA-seq hypothesis verification
  (scrnaseq-hypothesis-verification) or annotation of already-confirmed loci
  (sv-site-annotation).

## Standing rules (every run)

- Verdict wording stops at the achieved tier: "candidate" until read-level
  breakpoint confirmation; coverage/depth evidence alone never yields
  "confirmed SV".
- n=1 per group → individual-specific or group-level trend wording only;
  no condition/aging causal claims.
- Statistically non-significant results get no figure and no conclusion
  slot; the drawn set must be the tested set.
- Enumerate confounds, circularity, and evidence independence in the README
  BEFORE the user asks; a verdict that survives its own critique is the
  deliverable.

## Procedure

1. **Lock the measurement口径 first.** Before any new analysis, reproduce the
   original artifact table exactly (row count AND coordinates) — run under
   both plausible alignment filters (primary-only vs all records) and keep
   the one that matches exactly; that is the artifact's口径. Report the
   reproduction line (e.g. `exact=53/53`) as the run's self-check baseline.
   Every later quantity uses that same filter (P6 in
   bioinformatics-coverage-analysis).
2. **Confound sweep, cheapest first:**
   - sequencing depth imbalance: deterministically downsample the deeper
     sample (md5(read name) < p_keep) to matched window depth, re-run the
     scan with identical thresholds; candidates that vanish or appear in
     both samples are downgraded — write them out individually, not as counts.
   - mappability: MAPQ spectrum / supplementary fraction per locus; where
     both samples sit near MAPQ 0, nothing beyond "candidate" is supportable.
3. **Read-level breakpoint search** (the only decisive test against pure
   mapping failure): junction reads (M blocks anchored on both sides, D/N
   covering ≥50% of the interval or ≥1 kb boundary crossing) and boundary
   soft-clip pileups (≥500 bp); the MAPQ≥20 subset is the unique-anchor
   proxy. Check spannability first — candidate length vs read length:
   absence of junction reads over candidates longer than reads is a
   structural limit, report it as such, never as refutation.
4. **Orthogonal quantification with controls:** a depth-derived proxy
   (repeat CN = span depth / within-sample flank baseline) at candidate loci
   vs matched control loci not hit by candidates; oriented ratio
   (candidate sample / other sample) + exact two-sided sign test. The control
   distribution must be symmetric (centered log2 ratio ≈ 0) or the proxy
   carries a global bias and the test is void.
5. **Evidence tiers** (thresholds pre-registered and stated in the README):
   read-level junction (≥2 unique-anchor reads) > boundary soft-clip (≥2) >
   orthogonal depth pattern > coverage-only. Tier counts drive the summary
   figure; an empty top tier is drawn as a zero bar — the visual proof of the
   unmet confirmation bar.
6. **Companion README** (same directory as tables/figure): statistic
   definitions, operationalization with literature basis, a per-test table
   "which alternative explanation this eliminates and what entitles it to",
   number provenance table, limitations.

## Division of labor (see model-cost-pinning)

Pro writes the analysis scripts — the "wrong-but-plausible" statistics
sections (test universe, direction conventions, tier thresholds, coverage
filters) and all plotting code; flash runs the written scripts and reports
summary lines + output row counts against stated baselines. Time-box each
run with a stop-loss line.

## Pitfalls

- Measuring an interval with a filter other than the one that defined it
  fabricates depth inside zero-coverage intervals (secondary/supplementary
  leak of multi-mapping reads) and flips `depth == 0` tier tests — lock the
  filter by exact reproduction (step 1) and never mix filters in one run.
- Circularity: candidates defined by non-mapping that then "overlap the
  repeat annotation" restate their own definition. Expected by construction;
  never cite the overlap as independent support.
- Concordant readouts from one alignment set (a gap plus a depth deficit at
  the same locus) add weight, not independence. The tier cannot rise without
  external evidence: junction reads, an orthogonal method, or new data.
- Candidates defined by zero coverage cannot yield partial-junction reads
  interior to the interval by construction; only whole-interval-spanning
  junction reads are informative, so the spannability ceiling decides how
  much the read-level test can ever say per locus.
- Median口径 for even n: the median is the mean of the two central values,
  not the upper-middle element. Pick one definition and use it in TSV,
  figure annotation and README — the two variants differ in the third
  decimal and will be cross-checked.
- Tier labels are user-facing category names ("other sample tiles gap"),
  not workflow jargon ("tier3"); plain words on the figure, definitions in
  the README.
