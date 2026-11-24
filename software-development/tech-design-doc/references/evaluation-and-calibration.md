# Evaluation & calibration patterns for design docs

Depth for docs whose plan has tunable parameters and an acceptance section.
Load when writing 效果评判, 试点验证标准, or a benchmark/calibration loop.

## Baseline protocol

- Baseline = the OLD code, run BEFORE any change lands. If code already
  landed uncommitted: `git stash` → run baseline → `git stash pop`; archive
  the numbers before treating the stage as accepted.
- Fixed benchmark set spanning the input-size range the design claims to
  cover (e.g. 0.5 / 5 / 50 GB), same machine, same data, archived.
- ≥3 repeats per config when noise plausibly exceeds the expected effect
  (env building, IO contention, cache state all pollute wall-clock);
  one warmup run discarded; report mean ± range, not single runs.
- Include at least one high-concurrency configuration if any stage's
  benefit only appears under concurrency.

## Per-phase expected effect sizes

Pattern: a stage/mechanism/expected-effect table, so each stage is judged
against what its mechanism can actually deliver.

- Parallelism-unlock stages (raising a global core cap) can show large
  headline-metric wins.
- Robustness/precision stages (retry, calibration, per-unit scaling) show
  value in CONSTRAINT columns (0 OOM, 0 manual reruns, 0 stuck) and in
  high-concurrency configs; expecting headline wins from them sets the
  doc up to "pass" while proving nothing. When typical runs have few jobs
  per rule, scheduling density is not the bottleneck — say so.

## Benchmark calibration loop (tunable parameters)

1. Accumulate: per-job benchmark records (seconds, max_rss), append-only
   history keyed (unit, input_size, attempt); input_size measured with the
   SAME metric the scaling formula uses.
2. Censoring: a failed/OOM run's peak is right-censored (true need ≥
   observed) — never use it to lower a declared value; flag and exclude
   from downward fits.
3. "Best" is defined by the global objective, both directions cost:
   too low → retry waste; too high → less concurrent packing → longer
   total runtime. Operationalize as p90 of historical peaks × safety
   factor (1.3 initially, narrow as data accumulates); keep these as the
   only two global hyperparameters.
4. Fit gate: ≥3 data points before fitting shape parameters; 1–2 points
   calibrate only the anchor value; 0 points stay static. Once ≥3 measured
   points exist for a unit, lookup/linear interpolation beats parametric
   extrapolation of hand-guessed parameters — keep the formula for cold
   start only (new units, out-of-range sizes).
5. Suggest-table + human merge: output unit / current / suggested /
   n / input range / residual; human reviews, merges into config as a
   git-tracked revertible change; scripts never auto-write config.
6. Anti-oscillation: cap each round's adjustment (±30%); require two
   consecutive same-direction calibrations to exceed the cap; skip
   thin-data units.

## Anchor determination recipe (baseline-anchored parameters)

- Anchor = the input scale at which the existing hand-tuned value was
  validated. Scan historical run configs (workflow raw.json or
  equivalents) for real input sizes; report the per-workflow distribution.
- Spans of orders of magnitude → no global anchor; set per rule:
  tuning-data scale > historical median > first real dataset.
- A mis-set anchor costs efficiency, not safety (caps + retry backstop),
  and can be re-anchored later by equivalent recomputation at the
  baseline point (behavior-preserving).
