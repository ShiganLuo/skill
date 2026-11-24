# Expression Effect Designs: variant/gene-set effects in small grouped cohorts

Designs for asking "does carrying a variant (or gene-set membership) change a gene's
expression, and is that effect different between groups" — typical setting: 2 groups ×
2 samples, per-sample variant/gene sets, RNA-seq expression matrix.

## The Δ (carrier-vs-others) design and its group-shift confound

Baseline design: for each gene carried by sample s, Δ = expr(s) − mean(expr(other
samples)). **When the baseline contains samples from the other group, Δ absorbs the
group-level expression shift**: in a 2×2 design Δ = (2/3)·group_shift + carrier_effect,
so a group difference in Δ can be pure design artifact (random gene sets reproduce it).

Procedure (in this order):
1. Compute Δ as designed, but ALWAYS run a **size-matched random-feature null control**
   (same statistic on random expressed-gene sets, ≥20 repeats) — the null shows how much
   of Δ is the design artifact. Report Δ minus null, never raw Δ alone.
2. Measure the carrier effect itself with the **within-group contrast**:
   Δ' = expr(carrier) − expr(same-group partner), skipping features carried by both
   samples of the group. This cancels the group shift exactly; its null is ~0.
3. Only a Δ' shift beyond the random-gene null is a carrier effect; a raw-Δ group
   difference that the null reproduces is a design artifact.

## Independence rules

- Gene×sample carrier events are NOT independent observations: the same gene carried
  by two samples of a group, and events sharing baseline samples in their Δ, break iid.
  Do not feed event rows to a t/Mann-Whitney test as if independent — summarize per
  group and permute at the unit that was actually randomized (sample or gene set).
- With n=2 per group, distribution comparisons are descriptive: give medians, effect
  direction, and the null; don't lean on asymptotic p-values.

## Variant-expression spot checks (before any VAF comparison)

- An allele fraction of 1.0 from 2–3 reads is noise — always report depth beside AF,
  and stratify or filter by depth before comparing AF distributions between groups.
- Two variant sites closer than one read length with identical RNA counts are ONE event
  (the same reads) — collapse before counting or the n is inflated.
- When assigning variants to genes, an empty annotation lookup must be verified: a
  silently failing lookup tool (missing binary, wrong chrom naming) produces the same
  'no gene' as a true intergenic site. Spot-check one known-genic site first.
