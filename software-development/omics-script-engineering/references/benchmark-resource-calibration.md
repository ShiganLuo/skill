# Benchmark → resource calibration (Omics)

Run after every workflow run that produced benchmarks (`log/**/<rule>.benchmark.tsv|.txt`):
feed the run through the repo's fixed script and let IT update `config/<WF>.json` —
never hand-edit resource values.

## Procedure

```bash
python3 src/common/util/calibrate_resources.py \
  --root <run_outdir> [--root <run_outdir2> ...] --history <caller-chosen> \
  --config config/<WF>.json --apply
```

1. The script appends observations to `resource_history.tsv` (append-only;
   single `--root` defaults to `<root>/resource_history.tsv`), writes
   `resources_suggest.tsv`, and with `--apply` writes
   `resources.<rule>.mem_mb` back into the config (indent/键序 preserved).
   Cross-project accumulation: repeat `--root` per project — observations
   merge into ONE history, and `--history` is REQUIRED (the history location
   is caller-chosen each time; never bake a shared path into procedure or
   docs). Both tsvs stay out of the repo tree.
2. Review the `note` column before trusting a merge: for rules already in
   config, `insufficient points(n<3)` rows are informational and NOT applied
   (样本不足不动); `family aggregate` rows are contrast/家族 aggregates,
   never rule keys; `not in config resources(--apply 新建条目)` rows create a
   new `resources.<rule>` entry on `--apply` already at n≥1 (first real
   dataset anchors the value — 单点锚定; no ±30% damping on first write).
3. Commit the config change alone (git 留痕, one commit, revertible).

Guardrails (built in): suggestion = observed max_rss p90 × 1.3; single
update clamped to ±30% of the declared value (anti-oscillation); rounded;
no-change rows skipped; OOM observations are censored LOWER BOUNDS
(`.OOM` marker beside the benchmark file) — they can raise but never lower
a suggestion.

## Pitfalls

- snakemake benchmark `max_rss` is **MB**. Treating it as KB shrinks
  suggestions ~1000×, and the ±30% damper then wrongly LOWERS big-memory
  rules toward the bogus value.
- Rule-key mapping: benchmark filename minus `.benchmark.*` is the rule
  name; mismatches live in the script's `RULE_ALIASES` / `SUFFIX_ALIASES`
  (e.g. `hisat2_build`→`hisat2_index`, `RNAseq_report`→`generate_report`,
  `<contrast>.gsea`→`function_gsea`). PE/SE rules sharing ONE benchmark
  filename (`bowtie2_align`, `trimming`) attribute per ROW via the run's
  `raw.json` sample layout (`Params.workflow.genome_paired_samples` /
  `genome_single_samples`); rows that cannot be attributed are dropped,
  never guessed. Two rules writing the SAME benchmark path (e.g.
  DESeq2_TEcount + DESeq2_TElocal both `{contrast}.benchmark.tsv`) are
  unattributable — leave those rules unchanged and say so.
- `scale` rules: `mem_mb` is the base at `ref_input_size`. The p90×1.3
  comparison is apples-to-apples only when the observed input size ≈ ref
  (scale factor ≈ 1); otherwise divide the observed need by
  `fixed_frac + (1-fixed_frac) × size/ref` before damping.
- Scale rules (`scale` block present): the calibration target is the WHOLE
  curve `mem = A + B×size`, not the base. The script fits a+b×size to
  (input_size, max_rss) points (OOM rows raise, never lower), multiplies the
  safety factor onto the fitted curve, and re-anchors per 设计 §6.2:
  `ref_input_size` = median observed size, `base_mem_mb` = A + B×ref
  (= the `mem_mb` key), `fixed_frac` = A/base. Changing
  fixed_frac/ref_input_size requires n≥3, ≥2 distinct sizes and span
  ≥ `--fit-min-span` (default 3×) — narrow-band slopes are not identifiable;
  below the gate only base is calibrated (normalized by the old scale shape
  `fixed_frac + (1-fixed_frac)×size/ref`). `--apply` writes
  `scale.ref_input_size`/`scale.fixed_frac` too (new scale blocks only on a
  qualified fit; their min/max default to 0.5×/4× base and are flagged for
  review). Curve guardrail replaces value damping: new vs old curve within
  ±30% at every observed size incl. ref (bisect-shrink toward the old curve
  otherwise); an OOM floor unreachable within the cap is noted for manual
  release after two same-direction runs (§6.4). Fitting uses ONE size metric
  and ONE size provenance per rule (job-input sizes preferred; raw-link
  fallback never mixed in) — mismatched rows are counted in `note` and
  excluded. Row input sizes come from `.snakemake/metadata` job inputs
  (same 口径 as runtime `input_size`), fallback `common/1_raw_data/<sample>/`,
  else blank (excluded from fits, never guessed); history columns
  `input_size_mb`/`size_metric`/`size_src` migrate old tables automatically.
  `threads` and scale min/max are never calibrated.
