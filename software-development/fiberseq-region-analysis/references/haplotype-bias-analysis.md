# Haplotype-bias analysis (hap1 vs hap2 over phased Fiber-seq)

Test allele-specific accessibility / nucleosome / FIRE / m6A differences
between the two haplotypes of ONE phased individual. Deliverable pattern:
`fiberseq_analysis/haplotype/` (scripts/, commands.sh, README with
口径 + statistical definitions + citations, conclusion_figures/, per-sample
result tables).

## Inputs

- Per-hap element BEDs: `common/5_phased_bam/<s>/<s>.hap{1,2}.{msp,nuc,m6a,cpg}.bed.gz`
  (ft extract BED12, one record per alignment — block-level counting,
  sentinel strip, name dedup per SKILL.md pitfalls).
- Pooled calls: `common/4_elements/<s>/<s>.fire.bed.gz` (ft fire --extract,
  per-call records; skip unphased read names) and `<s>.fire_peaks.bed`.
- Cross-check tables: `fiberseq_analysis/quant/<s>/<s>.hap{1,2}.region_quant.tsv`
  (n_fibers, m6a_per_fiber). Its percent_accessible/nuc_occupancy are
  span-degenerate on this input — do not test them; the table is a source
  of n_fibers (validation) and m6A density only.

## Region axes (use BOTH)

- Axis A: the sample's own FIRE peaks — sample-internal, symmetric to both
  haps (no allele ascertainment bias).
- Axis B: fixed 500bp windows genome-wide — fully neutral control axis.
- Filter every axis to regions with ≥10 fibers in EACH hap (aligns with
  haplotype_diff.py `-i 10`; keeps the 2×2 tables powered).

## Counting semantics (per region per hap)

- n_span: distinct read names whose alignment span overlaps the region.
- n_msp / n_nuc presence: ≥1 call block overlapping, names deduped.
- *_calls: total overlapping call blocks (split records NOT deduped).
- n_fire presence/calls: pooled FIRE records assigned by read name to a
  hap, INTERSECTED with the region's spanning-molecule set (x ≤ n invariant).
- m6A: engine `m6a_per_fiber` per region per hap (paired comparison).

## Tests and QC gates (all must pass before reading results)

- Presence metrics: per-region 2×2 Fisher two-sided + BH q<0.05 (log2FC
  pseudocount 1e-9 — haplotype_diff.py口径). Call densities and m6A:
  descriptive per-region columns + global Wilcoxon signed-rank across
  regions (region-level consistency only) — no per-region p for overdispersed
  counts.
- Invariant: x ≤ n in every row of every metric column.
- Validation: n_span == engine n_fibers on ALL shared regions; span balance
  hap1/hap2 ≈ 1.00 (else depth artifact — see mod-density-verification).

## Interpretation rules

- Report the fraction of regions with frac == 1.0 (presence saturation
  attenuates Fisher power); carry call-density metrics alongside.
- Every region-level p ships with its effect size (mean/median paired diff);
  a sub-percent shift is described as region-level consistency, never as a
  haplotype effect in the individual.
- Replication gate: a metric-level signal must appear in EVERY individual
  to enter conclusions; single-individual signals are reported as
  non-replicated and excluded.
- A previous span-based haplotype_diff run showing "0 significant regions"
  is the degeneracy artifact, not evidence of no allele bias.

## Deliverables

- `<s>.haplotype_bias_{firepeaks,win500bp,summary}.tsv` per sample (per-region
  counts + p/q/sig columns; summary carries tested counts, Wilcoxon p,
  effect sizes).
- scripts/build_hap_counts.py (streaming block counter, dual axes, one pass
  per axis type), haplotype_bias_stats.py (streaming Fisher+BH, Wilcoxon,
  m6A paired), make_figures.py (reads TSVs only, in-script bbox probe) — each
  with a synthetic smoke test covering sentinels, name dedup, zero-call
  fibers, unphased skips, the x≤n intersection, and window arithmetic.
- README cites Fisher (1922) JRSS, Benjamini & Hochberg (1995) JRSS-B,
  Wilcoxon (1945) Biometrics Bulletin for the test definitions.
