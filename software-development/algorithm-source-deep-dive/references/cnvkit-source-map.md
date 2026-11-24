# CNVkit source map & demo notes

Companion depth for the algorithm-source-deep-dive skill, specific to CNVkit
(github.com/etal/cnvkit). Line numbers rot — re-grep before citing.

## Working conda env for running cnvlib from a source checkout

```bash
conda create -y -n cnvdemo -c conda-forge python=3.12 numpy pandas scipy \
  biopython bioframe pysam pyfaidx statsmodels matplotlib reportlab fsspec
# CBS segmentation needs R DNAcopy:
Rscript -e 'install.packages("DNAcopy", repos="https://bioconductor.org/packages/3.18/bioc")'
# then in Python: sys.path.insert(0, <repo root>); import cnvlib
```

Incremental pip-install fallback order surfaced by import errors:
biopython → bioframe → statsmodels → pyfaidx.

## Source map (which file answers which question)

| Question | File | Key symbols |
|---|---|---|
| Per-bin depth definition | cnvlib/coverage.py | `region_depth_count` (depth = aligned bases / bin width; `--no-overlap` merges mate overlap, FFPE) |
| Reference pooling math | cnvlib/reference.py | `combine_probes` → `load_sample_block` → `summarize_info` (biweight location/midvariance), `bias_correct_logr`, `shift_sex_chroms` |
| Bias correction | cnvlib/fix.py | `do_fix`, `mask_bad_bins`, `center_by_window` (shuffle → sort by covariate → rolling median → subtract; seed fixed), `get_edge_bias`/`edge_losses`/`edge_gains` (analytic i/2t insert-size model), `apply_weights` (weight ≈ 1 − variance) |
| Robust stats | cnvlib/descriptives.py | `biweight_location` (c=6), `biweight_midvariance` (c=9) |
| Segmentation | cnvlib/segmentation/ | `cbs.py` (embedded R script, DNAcopy::segment, alpha=1e-4, weighted means recomputed), `haar.py` (`haarSeg`, `FDRThres` BH-FDR, MAD σ estimate, `one_chrom_baf` depth∪BAF breakpoint union), `hmm.py` (states=(cn, minor), Gaussian + beta-binomial emissions, p_stay = exp(−d/5Mb), `grid_search_purity_ploidy`, `variants_in_segment` 2-state BAF re-segmentation) |
| Absolute copy number | cnvlib/call.py | `_log2_ratio_to_absolute` (n = (r·2^v − x(1−p))/p), `rescale_baf`, cn1/cn2 via `upper_baf = |baf−0.5|+0.5` |
| Bin-level tests | cnvlib/bintest.py | `z_prob` (sd = sqrt(1 − weight)), `p_adjust_bh` |
| Data containers | cnvlib/cnary.py, vary.py | `CopyNumArray` (`center_all` two-level median), `VariantArray` (`baf_by_ranges` mirrors BAF above/below 0.5 then medians) |

Signal usage: depth is the only mandatory channel; BAF joins via
`--variants` (three entry paths by segmenter); no read-pair/split-read
evidence anywhere — pair with Delly/Manta for breakpoints.

## Demo tuning notes (from the working pipeline in ngs_cnv_report_work/cnvkit_demo)

- Keep most simulated bins neutral, events focal: with the majority of bins in
  events, the GC sliding-median correction loses its neutral reference and the
  correction metric worsens after "fix".
- Score GC correction by GC-decile group-mean log2 range (before/after), not
  Pearson r: when bias amplitude ≲ noise the correlation is insensitive, and
  residual-after-fit metrics absorb the effect entirely.
- HMM purity/ploidy output: `segarr.meta["purity_results"]` is a DataFrame with
  columns purity/ploidy/score sorted by score descending — best row is
  `.iloc[0]`.
- Fixed RNG seed (CNVkit itself uses 0xA5EED) for reproducible runs.
- matplotlib CJK: `plt.rcParams["font.sans-serif"] = ["Noto Sans CJK SC"]`,
  `plt.rcParams["axes.unicode_minus"] = False`.
- Verified end-to-end results: CBS recovers all planted copy-number steps
  (max error ≈ 0.06 log2), HMM grid search estimates purity within ~0.05 of
  truth, purity-rescaled `call` hits the planted absolute copy numbers.

## Extending to the BAF channel (planned, not yet built)

Add germline het SNPs: 2-5 per bin; minor-allele counts binomial-sampled per
segment type (neutral p=0.5, cn=1 p=1.0, cnLOH p=1.0 with flat depth); write a
minimal VCF, then:

- `segment --method hmm-tumor --variants` → state space expands to (cn, minor);
  cnLOH flagged at state level (E[BAF] formula separates cn=2/minor=1 from
  cn=2/minor=0 that depth cannot).
- `segment --method cbs --variants` → `variants_in_segment` inserts BAF
  breakpoints inside segments (2-state HMM, p_stay=0.99, ≥50 SNVs required).
- `call --variants ... --purity` → `baf`/`nbaf` columns, `rescale_baf`
  (t_baf = (obs − 0.5(1−p))/p), cn1 = round(cn · upper_baf), cn2 = cn − cn1.

## Why the depth model is multiplicative (evidence digest)

E[reads] = f(cn)·g(GC)·h(mappability)·m. Counting process, not an assumption:
each factor is a proportion (template doubling; PCR efficiency^cycles;
alignment retention; library pool share). Discriminating tests on CNVkit test
data (`test/formats/`):

1. Same panel, cross-sample Δlog2 ⊥ GC (corr ≈ 0, robust sd ≈ 0.20 log2);
   additive bias would survive the subtraction.
2. Female − male chrX after autosome baseline correction = +1.009 and +0.998
   across two independent sample pairs; theory log2(2/1) = +1.000. Additive
   models make no such parameter-free prediction.
3. Per-bin identity depth-ratio = 2^Δlog2 holds exactly (33k bins); binned
   ratios match predictions across ±2 log2.
4. Factor → 0 collapses the product: female chrY (0 copies) sits at the −20
   sentinel — an interaction effect only multiplicative structure allows.

Noise layer is additive-Poisson on top of the multiplicative signal, so in log
domain sd ≈ 1.44/√λ — this is why `apply_weights` sets weight ≈ 1 − variance
and `bintest` uses sd = sqrt(1 − weight).
