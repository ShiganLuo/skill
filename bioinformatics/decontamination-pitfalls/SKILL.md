---
name: decontamination-pitfalls
description: Use when running or reviewing scRNA-seq decontamination.
tags: [bioinformatics, scrnaseq, decontamination, quality-control]
version: "1.0"
author: hermes
license: MIT
metadata:
  hermes:
    tags: [bioinformatics, scrnaseq, decontamination, quality-control]
    related_skills: [omics-module-runs, scrnaseq-auto-annotation]
---

# Decontamination (ambient RNA correction) pitfalls

## When to Use
- Running or reviewing ambient-RNA/contamination correction modules (e.g. Omics
  modules/decontamination) on scRNA-seq count matrices
- Acceptance-reviewing a corrected matrix before downstream analysis, or diagnosing
  suspiciously large removal, collapsed gene detection, or inflated rho

## Lessons

Lessons from Lung scTE runs (2026-12): 36-cluster/floor/2-refit run removed 50.6% of
UMIs and destroyed low-expression genes; the corrected matrix was unusable for
downstream until both the source-label granularity and the rounding convention were
fixed (18-cluster/round/2-refit run removed 14.0%, retained 96.1% of gene detection).

## Lessons

- Use coarse source labels for cross-label contamination models. With per-cluster
  sources, sister clusters' shared true co-expression is counted as cross-label
  contamination and subtracted (sister pairs had log-profile Pearson 0.93-0.998 vs
  0.815 median for random pairs). Before choosing Leiden resolution, scan cluster
  profile collinearity and prefer the finest resolution whose max pairwise profile
  correlation < 0.95; if no resolution qualifies, merge collinear clusters before
  fitting. Document the residual collinear pairs in the deliverable.
- Never subtract fractional expected contamination with floor rounding:
  floor(integer - epsilon) = integer - 1, so every gene with any expected
  contamination loses >=1 UMI and low-expression genes are mass-zeroed (gene
  detection fell 81% while model-attributed contamination was only 29% of UMIs).
  Use round. Verify: per-cell removed fraction should track rho per bin, and
  sum(n*rho) must roughly equal the actually removed UMI total.
- Refit rounds ratchet when round-1 over-attributes: in the 36-cluster run, 5,108 of
  11,303 cells with round-1 rho<0.05 were later stripped (median 2,526 UMI). With
  sane labels the ratchet is bounded, but the min_rho gate applies per round - cells
  can cross the threshold between rounds. Always quantify removal among rho<0.05
  cells instead of trusting the gate description.
- Acceptance checks for a decontamination run (compute all on the real matrices):
  total removed UMI fraction, median gene/count retention, identity-panel home
  retention >=0.9 (config panels; home = cluster with max before-p50), per-cell
  removed-vs-rho monotonicity (Spearman), and figure co-location (estimated rho vs
  removed fraction maps). Report per-cluster removal outliers separately - residual
  collinear clusters show rho~1 with removal far above everything else.
- Long runs and full-matrix verification die under the ~4GB Hermes memcg limit; run
  them via `systemd-run --user --scope` and inside scanpy.sif with
  `apptainer exec --bind /data/16T` (/data/16T is NOT auto-bound). h5py streaming of
  counts and scipy.stats survive in the default interpreter; anndata embedding loads
  do not.
- `run_module.py --test shell` wipes declared outputs of the target outdir when run
  against a real config - smoke-test only with a scratch outdir (see omics-module-runs
  skill).
