---
name: partial-data-testing
description: Use when validating scripts. Test on subsets, not full data.
---

# Partial-Data Testing

## Rules

- NEVER run full-size data just to verify a script works. Generate a small
  synthetic dataset (random seed fixed) or truncate real data to a few
  records FIRST, then validate on that. Seconds, not minutes/hours.
- Benchmarks on full data only when the user explicitly asks for a
  real-runtime estimate, and even then sample a subset and extrapolate.
- A synthetic fixture must cover the edge cases the rewrite touches
  (e.g. multi-block fibers, overlapping elements, multiple chromosomes,
  clipped windows) - otherwise the equivalence check is theater.
- Big-file slowness is a bug to fix (parallel parsing, blocking), not a
  reason to make the user wait through full-size validation runs.
- If a validation run exceeds ~2 minutes, stop and ask - it should have
  been a subset run.

## Why

During the Fiberseq motif_scan/profile optimization (2026-10), repeated
full-size smoke tests burned ~10 min each and the user had to intervene
twice. Small-data equivalence checks caught real bugs (segmented
running-max, ID remapping) just as well - the full runs added no signal.
