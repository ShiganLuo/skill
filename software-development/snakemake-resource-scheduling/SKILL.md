---
name: snakemake-resource-scheduling
description: Use when wiring Snakemake resource budgets or auditing them.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [snakemake, scheduling, resources, io, performance]
    related_skills: [snakemake-run-triage, snakemake-config-modification, job-execution-monitoring]
---

# Snakemake Resource Scheduling

Pack jobs so Σ(resource) ≤ budget, prove the constraint binds, and measure
whether the change actually reduced load — with correct attribution.

## When to use

- Wiring `--resources` budgets, per-rule `resources:` declarations, or
  `--default-resources` floors into a snakemake invocation or its CLI builder.
- The user asks whether a resource limit / IO budget "helped" compared with a
  previous run.
- A declared resource seems to have no effect on concurrency.

## Procedure

### 1. Name the resource; wire both sides with THE SAME name

- Job side: `resources: <name>=<value>` per rule (values from config via the
  module's rule-res resolver).
- Global side: `--resources <name>=<budget>`.
- Floor for undeclared rules: `--default-resources <name>=<floor>`.

Pitfall: snakemake pairs global budgets to job requests BY NAME and silently
ignores mismatches — `--resources foo=N` never constrains jobs consuming
`bar`, with no warning; jobs run unbounded. A global pool nothing consumes is
a no-op; a resource jobs consume with no global pool is unbounded. Budget
CONCEPT names (CLI flags, config caps keys) may legitimately differ from the
SCHEDULER pool name — but the pool must always be emitted under the job-side
name. In the Omics repo this distinction is deliberate (caps key
`disk_bandwidth_budget_mb_s` vs pool `io_bandwidth_mb_s`): never "unify" the
two names without checking both channels.

Pitfall: a job declaring ≥ budget never schedules (permanent defer). Clamp
declared values to the budget on the config side (caps channel) — clamping is
a separate channel from the pool; a caps entry alone does not constrain the
scheduler, and a rule-level `resources:` alone is inert without a global pool
(snakemake-run-triage).

Pitfall: keep floor × realistic concurrency ≪ budget, or undeclared rules
starve heavy ones. Before adding `--default-resources`, check the installed
snakemake's preset set — the flag can activate unrelated mem/disk defaults
sized from input (snakemake-run-triage).

### 2. Assert at the emission site

Import the CLI builder (e.g. run.py's `build_snakemake_cmd`) and assert the
emitted `--resources` tokens contain `<name>=<budget>` and that no stale pool
name survives. Hand-testing snakemake flags validates the flags, not the code
that builds them.

### 3. Probe that the constraint binds

Run `scripts/resource_packing_probe.py` (N sleep jobs of weight W under
budget B): expected max concurrency = min(N, B//W) with matched names, and N
(unbounded) with a deliberately mismatched pool name. Probe BOTH arms before
trusting any wiring change — the mismatched arm is the regression test for
the name-pairing trap.

### 4. Evaluate the effect, attribute correctly

Compare per-device disk history across run windows —
`references/io-load-comparison.md`. Always-on rule: before crediting the
scheduling/limiting change for a load drop, rule out confounders first (tmp
dir device relocation, pipeline phase mix, input size, unrelated host jobs)
and report what each device did in the same windows. A user challenging the
attribution is asking for this breakdown, not for a defense of the change.

### 5. Calibrate declared values from accumulated benchmarks

When several real runs of one workflow have accumulated, update per-rule
mem/coefficients with the repo's calibration loop
(`src/common/util/calibrate_resources.py`, design doc
docs/resource-balancing-proposal.md §6): benchmark tsv → append-only
resource_history.tsv → resources_suggest.tsv → `--apply` writes
`resources.<rule>.mem_mb` and, when the curve fit passes, `scale`.
Always-on rules: review the suggest table (deltas, fit span, note column)
BEFORE `--apply`; never let io values auto-apply (design keeps io manual —
name any unmerged io in the handoff); new scale min/max are provisional
(0.5×/4× base) and flagged for human review — surface them; commit the
config change alone with the data source (result run ids), rows used, and
written/skipped counts in the message. Full procedure, thresholds, and
attribution pitfalls: `references/resource-calibration.md`.

## References

- `references/io-load-comparison.md` — sar-based per-device IO comparison
  across run windows; attribution checklist; concurrency-reconstruction
  pitfalls.
- `references/resource-calibration.md` — benchmark→history→suggest→--apply
  calibration loop: multi-run aggregation, fit thresholds, apply guardrails,
  attribution pitfalls.
- `scripts/resource_packing_probe.py` — reproducible matched/mismatched
  binding probe.
