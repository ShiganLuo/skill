# CNV demo-data simulation & semantics cheat-sheet

Depth for demos that simulate CNV data or explain CNVkit-family semantics. Distilled from a validated end-to-end demo (400 synthetic bins, purity 0.7, target/antitarget-free single chromosome).

## Forward model

- Expected signal (matches `hmm.py::_expected_log2`): `E[log2] = log2((p·cn + (1−p)·2) / (p·ploidy + (1−p)·2))` with p = purity, cn = segment copy number, ploidy = host ploidy. The raw neutral value is 0 only because numerator = denominator when ploidy = 2 — state this in the doc, or readers trip on the constant offset.
- Reads: Poisson around `base_depth · 2^log2`; add GC bias as e.g. `−k·(gc−0.5)^2` plus Gaussian noise; floor zero depths before log2.
- Keep CNV events focal (~5–15% of bins each). If CNV bins dominate, a sliding-median GC correction loses its neutral anchor and flattens real signal — bias metrics then look *worse* after correction and the demo's conclusion inverts. This is a real property of the algorithm (windows along sorted-GC assume CNV averages to zero within a window), not a bug.

## Quantifying bias correction

- Use the GC-decile group-mean profile range: `pd.qcut(gc, 10)` → per-group mean log2 → `max − min`, computed before and after. Report the theoretical bias amplitude alongside as a reference frame.
- A single `corr(log2, (gc−0.5)^2)` is blind when bias amplitude ≲ noise sd — do not use it as a before/after metric, and do not fit out the quadratic first (that absorbs the very bias being measured).

## Call semantics worth demoing

- `call --method threshold` implicitly assumes purity = 0.5: default cutoffs `(−1.1, −0.25, +0.2, +0.7)` derive from `log2(2:6/4)` ± 0.1 noise margin (docstring of `absolute_threshold`). Skipping purity correction systematically under-calls amplifications — demo both methods on the same `.cns`.
- Purity rescale (clonal): `n = (r·2^v − x·(1−p)) / p`; negative results clamp to 0 (homozygous deletion below the normal-contamination floor).
- Allele decomposition: `upper_baf = |baf − 0.5| + 0.5`; `cn1 = round(cn · upper_baf)` clipped to `[0, cn]`; `cn2 = cn − cn1`. cn=2 with baf→1 ⇒ cnLOH (cn1=2, cn2=0); cn=1, baf=0 ⇒ hemizygous loss. NaN baf ⇒ NaN cn1/cn2 (no guessing).
- HMM (purity, ploidy) grid search results live in `segarr.meta["purity_results"]` — a DataFrame with columns `purity/ploidy/score` sorted by score descending, so `iloc[0]` is the best. There is no `meta['purity']` shortcut.
- BAF aggregation mirrors first (`0.5 + |baf − 0.5|`) then medians — phasing makes 0.4 and 0.6 the same evidence; aggregating unmirrored BAF drags medians toward 0.5 and dilutes LOH.
- Segmentation BAF dispatch (`--variants`): CBS/none re-segment each segment with a 2-state HMM on mirrored BAF (`variants_in_segment`, ≥50 SNVs); haar unions log2 and BAF breakpoints (`one_chrom_baf`); hmm-tumor/germline model BAF jointly via beta-binomial emissions. Demo the contrast on one cnLOH segment (flat depth, BAF→1) — depth-only methods cannot see it.

## Multiplicative depth model — falsification on real data

The bias model `depth = f(cn)·g(GC)·h(mappability)·m` is derivable from the counting process (each factor is a ratio applied to molecule counts), not fitted. It makes parameter-free predictions testable on any real `.cnn` set; use these as the demo's evidence layer:

- Same panel, two samples: after log2 subtraction the GC factor cancels — corr(Δlog2, GC) ≈ 0 (measured robust sd ≈ 0.2). Under an additive-bias model the difference retains GC dependence.
- Ploidy: female/male chrX log2 difference must equal log2(2) = +1.000 exactly (measured +1.009 and +0.998 on two sample pairs, after subtracting the autosomal median shift). Additive models have no such prediction.
- Per-bin identity `depth_ratio = 2^Δlog2` (correlation 1.0 by construction — use it to sanity-check column consistency, not as evidence).
- Signal is multiplicative, noise additive: `reads = fghm·λ0 + ε, ε~Poisson`; in log space noise becomes relative with var ≈ 1/λ — this is why CNVkit weights look like `weight ≈ 1 − variance` and `bintest` uses `sd = sqrt(1 − weight)`.

## Baseline identifiability — why PON regression works and sample-self regression eats signal

Decomposition after log: `y = tv(cn) + b(GC) + e`. A baseline subtraction removes b cleanly iff the baseline estimate comes from tv-free data (or tv ⊥ covariate). Falsification matrix (`test_baseline_regression.py` pattern; 2000 bins, bias 2.3 log2, truth cn=2/1/4, p=0.7; scenario B puts the deletion at the GC maximum to induce collinearity):

| Route | Baseline from | Scenario A del-error | Scenario B del-error |
|---|---|---|---|
| uncorrected | — | −0.02 | −1.35 |
| M1 parametric `y~poly(GC)` | sample itself | −0.03 | +0.29 (47% of signal absorbed) |
| M2 sliding median (CNVkit) | sample itself | −0.00 | +0.57 (92% absorbed) |
| M3 PON subtraction | 30 normals | +0.01 | −0.00 ✓ |

- M1 collides: y's GC-covariant component is `b + tv·corr(cn,GC)`; OLS cannot split them and removes both. CNVkit deliberately never fits a parametric GC curve to a sample's own log2.
- M2 is controlled: its assumption is "CNV averages to zero within a window" — the shuffle-then-sort-by-GC in `center_by_window` maintains it only when tv ⊥ GC. Legitimate uses: on normals (tv=0 by definition) and post-PON residual sweeps.
- M3 is the identifiability source: normals have tv=0, so a robust per-bin center is an unbiased signal-free estimate of b. Practical corollary: never build a PON from pooled tumor samples — pooled-tumor baselines carry CNV and shrink every sample's calling toward the pool's average tumor map.
- Do-file note: `reference-tr.cnn`-style test references use `chr`-prefixed contigs while sample `.cnn` files in the same tree may not, and target/antitarget bin coordinates do not intersect — match contig names AND coordinate ranges before intersecting indexes.

## Verified tool-table facts (WES/tumor CNV callers)

Each fact below was checked against the paper abstract, package documentation, or the paper's equations — reuse instead of re-deriving, and re-check if a table is regenerated with different content.

- **ExomeDepth** (Plagnol 2012, PMID 22942019, CRAN): beta-binomial emission on the sample's share of (sample + control) read counts, fitted via the `aod` package; **not an HMM** — per-window three-state (deletion/normal/duplication) likelihood. Signature feature: exhaustively searches control-sample combinations and keeps the set with maximal correlation to the test sample. WES/targeted: a control sample is **mandatory**.
- **exomeCopy** (Love 2011, PMID 23089826, Bioconductor): negative-binomial emission HMM, states S ∈ {0..4}; mean μ_ti = (S_i/d)·(x_t*·β) — states differ *only* by the discrete scaling of a covariate regression baseline (median background depth, window width, GC² terms); φ scalar (exomeCopy) or covariate-linear (exomeCopyVar); Viterbi decode. Cross-platform control sets work, so unpaired analysis is fine.
- These two are sibling methods routinely confused — a survey table had crossed their PMIDs. Do not merge or rename them; both are real, distinct packages (CRAN vs Bioconductor).
- **XHMM** (Fromer 2012, PMID 23040492): abstract states it verbatim — PCA to normalize exome read depth + HMM for exon-resolution CNVs. Germline/cohort framing.
- **Control-FREEC** (Boeva 2012, PMID 22155870): README verbatim — a matched-normal control is *optional for WGS* but *mandatory for WES/targeted*. Never describe it as unpaired for WES; GC and mappability correction are WGS-side features.
- **TITAN** (Ha 2014, PMID 25060187): a generative **factorial two-chain HMM** (hidden genotype chain + hidden clonal-cluster chain); RD Gaussian emission + binomial reference-allele emission. WGS native; targeted/exome is a later extension (Bioconductor biocViews carries ExomeSeq). Calling it a 'Bayesian mixture model' is secondhand drift — the paper's own framing is the factorial HMM.
- **PureCN** (Riester 2016, PMID 27999612): maximum-likelihood optimization of purity/ploidy exploiting SNV allelic fractions, plus joint SNV somatic/clonality classification; targeted-native, works without a matched normal. Not a mixture-model generative framework.
- **GATK-gCNV** has no standalone methods paper — cite the gnomAD-SV resource (Collins 2020, PMID 32461652) with an explicit table footnote; E-M joint genotyping + HMM per GATK docs.
- **FACETS** (Arora 2022) supports WGS/WES/targeted in one pipeline (abstract lists all three); **Sequenza** (Favero 2015) abstract opens with 'Exome or whole-genome deep sequencing of tumor DNA along with paired normal DNA'.
- **Attribution discipline for background CNV papers**: Mills 2011 (PMID 21293372) IS the 1000 Genomes Project pilot SV-map paper (author list credits the 1000GP Consortium; 185 genomes, 22,025 deletions + 6,000 SVs). Conrad 2010 (PMID 19812545) is an independent array-based CNV map (Sanger/CSHL; 42M probes, 11,700 CNVs, 450 genotyped HapMap individuals) — NOT a 1000GP publication. Cite them as 'early CNV maps and the 1000 Genomes Project', never both under 'the 1000 Genomes Project showed'. The per-genome count 'hundreds to ~1000 CNVs' matches common-CNV conventions (1000GP phase 3 medians: ~2788 deletion alleles + ~340 mCNV + ~17 duplication alleles per individual, Sudmant 2015 Table 1) — conservative but acceptable. Zarrei 2015 (PMID 25645873) is the curated CNV-map review (4.8–9.5% of genome affected) if a single citation is needed.
- **Full-text claims need full-text retrieval**: abstracts omit method details (e.g. whether a tool's inference is Viterbi vs variational). For model-structure claims pull the PMC full text; confirm `inEPMC == "Y"` first, and beware stale-wrong-PMC lookups — verify the fetched page's title matches the target paper before quoting.
- **Terminology drift watch in generated survey text**: 'mutational signature' was once rendered as the nonstandard coinage 突变签码; the accepted Chinese term is 突变特征/突变签名. 'cnv 与 SNV/SV/MBA' was a generated placeholder — MBA is not a standard variant class (standard set: SNV/InDel/MNV/CNV/SV/complex); the intended meaning was joint interpretation across variant types AND dimension-level markers (TMB/MSI/HRD signatures). Sweep generated prose for both when regenerating survey reports.

Transcribing equations from a PMC paper: formulas render as jpg images on `cdn.ncbi.nlm.nih.gov/pmc/blobs/...` — extract `<img>` URLs from the PMC HTML in document order, download, and read each with vision; transcribe the equation verbatim (subscripts, which factor carries the state S_i, where the dispersion sits) before describing the model. Text scraped from the HTML page omits every equation.

## Known-good environment on this machine

- Bio-stack python: `/home/luosg/miniforge3/envs/cnvdemo/bin/python` (numpy, pandas, scipy, biopython, bioframe, pysam, pyfaidx, statsmodels, matplotlib, reportlab, fsspec).
- CNVkit source: `/data/16T/luosg/workflow/cnvkit` — import via `sys.path.insert(0, ...)`. Repo `AGENTS.md` documents internal invariants (sex-chromosome handling, NaN weight safety) worth honoring in demos.
- System R has DNAcopy installed, so the CBS path runs; haar and hmm paths are pure Python.
- Prior deliverable set lives in `/data/16T/luosg/ngs_cnv_report_work/cnvkit_demo/` (demo pipeline, deep-dive doc, figure, outputs, plus falsification scripts `test_multiplicative.py`/`test_ratio.py`/`test_baseline_regression.py`, verification scripts `verify_table2.py`/`verify_table2_cols.py`/`table2_audit.py`, and an abstract-vs-claim batch checker pattern in the session scripts — extend it rather than rebuilding).
- The survey report docx in `/data/16T/luosg/ngs_cnv_report_work/` is **generated**: `build_spec.py` → `spec.json` → docx skill's `docx_create.py`. To change report content, edit `build_spec.py`, rerun it and `docx_create.py`, then `docx_validate.py`. Patching the docx in place diverges from the spec and the next regeneration reverts the edit.
- Table-audit protocol (proven on the 14-row tool table): `verify_table2.py` checks PMID→tool pairing (Europe PMC `EXT_ID`, first author + tool-name-in-abstract with hyphen/spacing variants), `verify_table2_cols.py` checks data-type and scenario claims against abstracts/READMEs, `table2_audit.py` records per-row conclusions. It caught a crossed PMID pair, a missing sibling tool, two invented model names, and a wrong unpaired-for-WES claim.
