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

## Module-pipeline single-unit smoke (fake root)

To exercise a Snakemake module's whole checkpoint chain on real data in
minutes, build a FAKE root instead of running the full tree:

1. `fake/<tissue>/<counter>/<mode_dir>/deg_<tissue>/<contrast>/<cell>/`
   holding a symlink to one real unit's DEG table; copy that
   tissue/counter's `compare_design.json` into `fake/<tissue>/<counter>/`.
2. Point the module's root at it in the config's OWN Params subtree
   (`Params.<module>.root`) and set `outdir`/`logdir` to scratch. A
   top-level `root` key is ignored: the module falls back to `indir` and
   the smoke silently scans the FULL tree.
3. Run the module's sentinel target (e.g. `enrichment.done`) with the
   same container flags the real run uses. The whole chain (unit
   discovery → data-driven rosters → per-set products → composite
   indexes → sentinel) then builds around the single unit in minutes.
4. Mirror the production config shape (figures on, optional legs on) —
   a tables-only smoke skips exactly the code paths that break on real
   names (parentheses, commas, slashes in set names).

Pitfalls:

- Two snakemake runs sharing one outdir race on discovery outputs
  (`units.txt`, rosters): the slower run's stale roster poisons the
  faster one with units the fake root cannot supply. Kill strays BY PID
  before rerunning — `pkill -f <pattern>` whose pattern text also
  appears in the kill command self-matches and aborts the cleanup
  mid-script, leaving both runs alive.
- A smoke run accidentally pointed at the real tree (root fallback) is
  still harmless IF its outdir is scratch — read-only inputs — but it
  will burn an hour; check the discovered unit count in the first
  checkpoint log line before letting it run.

## Why

During the Fiberseq motif_scan/profile optimization (2026-10), repeated
full-size smoke tests burned ~10 min each and the user had to intervene
twice. Small-data equivalence checks caught real bugs (segmented
running-max, ID remapping) just as well - the full runs added no signal.
