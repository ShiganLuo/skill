# Benchmark → resource calibration (Omics)

Run after every workflow run that produced benchmarks (`log/**/<rule>.benchmark.tsv|.txt`):
feed the run through the repo's fixed script and let IT update `config/<WF>.json` —
never hand-edit resource values.

## Procedure

```bash
python3 src/common/util/calibrate_resources.py \
  --root <run_outdir> --config config/<WF>.json --apply
```

1. The script appends observations to `resource_history.tsv` (append-only;
   default under `--root`; pass a shared `--history` path to accumulate
   across runs), writes `resources_suggest.tsv`, and with `--apply` writes
   `resources.<rule>.mem_mb` back into the config (indent/键序 preserved).
   Both tsvs stay in the run dir — never in the repo tree.
2. Review the `note` column before trusting a merge: rows marked
   `insufficient points(n<3)` are informational and NOT applied (样本不足不动),
   `not in config resources` rows were never mapped (see below).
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
- Only `mem_mb` is calibrated. `threads` (deliberately never scaled) and
  `scale` shape params are out of scope; refit `fixed_frac` only with ≥3
  points at DIFFERENT input sizes.
