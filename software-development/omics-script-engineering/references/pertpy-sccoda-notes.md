# pertpy scCODA effect-table notes

When reading or debugging `get_effect_df` output (e.g. the repo's
`modules/sccoda/bin/sccoda.py` DA deliverables):

- **Column schema drifts across pertpy versions** — the interval columns are
  whatever `az.summary` emitted at build time (`ETI 89% lower/upper` in
  older scCODA-era output, `HDI 3%/97%` in pertpy 1.0.3). A schema mismatch
  against an older reference run is version drift, not data corruption:
  never rename columns to fake the old schema; report what the installed
  version emits.
- **Repeated identical log2FC values across rows are by design.** log2FC =
  log2(expected-with-covariate / expected-baseline) AFTER compositional
  renormalization, so every row with `Final Parameter = 0` shares ONE
  constant offset (the renormalization shift of the non-zero rows), while
  rows with a real effect carry their own value. A "constant column" is
  therefore evidence that nothing was selected — not a broadcast bug (the
  real broadcast bug: snakemake-run-triage's scCODA shape pitfall).
- **`is_credible` can be True while effect = 0**: the report's
  `is_credible` (final_prob >= user threshold) and pertpy's own FDR
  threshold (which zeroes `Final Parameter`) are different gates — a
  "credible: 1 (0 up / 0 dn)" result is a no-effect outcome and must read
  as such, never as an effect of magnitude zero.
