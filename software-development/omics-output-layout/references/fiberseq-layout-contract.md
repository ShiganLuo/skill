# Fiberseq canonical layout contract

The agreed target layout for the Fiberseq workflow (post-redesign). Any
change to paths must keep all four consumers in sync: `node.py runFiberseq`
(registered targets), `subworkflow/Fiberseq.smk` (module configs), the
module `.smk` defaults + JSON defaults, and the docs output-quick-reference
table.

## Canonical paths (ONE location per artifact)

| Artifact | Canonical location | Notes |
|---|---|---|
| raw HiFi BAM links | `common/1_raw_data/<s>/` | symlinks to data dirs |
| ft prepare BAM | `common/2_fiberseq_bam/<s>/` | predict-m6a/add-nuc/fire |
| aligned sorted BAM | `common/3_align_bam/<s>/<s>.fiberseq.fire.sorted.bam` | the ONLY sorted BAM; call-peaks reads it in place |
| element BEDs (m6a/nuc/msp/cpg .bed.gz, fire_peaks.bed, fdr table, qc, fibers.bed, fibers.shuffled.bed) | `common/4_elements/<s>/` | authoritative element dir = analysis-family indir (renamed from 4_raw_results); fibers.bed + fibers.shuffled.bed are ft_call_peaks fdr-null artifacts written straight to the declared outputs (placeholder comment lines outside fdr mode / empty-BAM guard), registered in node.py |
| fire.bed.gz | `common/4_elements/<s>/<s>.fire.bed.gz` | bgzip+tabix; producing rule runs in the samtools env (bgzip/tabix absent from the fiberseq env) |
| phased + hap BAMs and hap element BEDs | `common/5_phased_bam/<s>/` | hiphase outdir; ft_split_hap/ft_extract_hap write here; `<s>.phased.vcf.gz` + `.tbi` are declared hiphase outputs and node.py-registered alongside `<s>.phased.bam` (hiphase writes the tbi itself) |
| coverage bigWigs | `common/6_coverage_bw/<s>/` | deeptools; `<s>.coverage.bw` is node.py-registered (feeds trackDb/regionplot) |
| analysis deliverables | `fiberseq_analysis/<module>/<sample\|contrast>/` | modules: annotate motif footprint nucpos quant(+matrix) track coactuation haplotype censat diff mods — NO `fiberseq_` prefix on subdirs |
| variation / eccdna / function / ldsc / genome | top level | never consolidated under fiberseq_analysis |
| command receipts | outdir `<rule>_<sample>.sh` (no timestamp, overwritten each run) + timestamped history in the FLAT pool `<OUTDIR_ROOT>/log/cmd/` | dual-write per modules.md; `OUTDIR_ROOT` (uppercase) + `RECEIPT_DIR` constants live in common.smk, every subworkflow passes `"OUTDIR_ROOT": outdir`; receipt paths NEVER derive from a module's `logdir` (it varies as log/, log/sample/, log/group/ by caller) and NEVER use per-key subdirs — this exact design was user-specified after several rejected alternatives; treat as fixed |

## mods (modification significance, family layout C)

`modules/fiberseq/mods/` (mods.smk + mods.json + mods.schema.json + bin/,
conda `../fiberseq.yaml` — the fiberseq SIF already carries the sci stack,
so the sigtest engine runs under it; no separate sigtest env is built).
Chain: `fiberseq_mods_longtable` (engine
`bin/extract_modification_longtable.py`: m6a/cpg BED12 call blocks over
FIRE peaks, calls-per-covering-fiber denominator = MSP overlap count, same
convention as quant_matrix) -> `mods/{metric}_long.tsv` (feature=region
`chrom:start-end|name`, sample, group, value) -> `fiberseq_mods_sigtest`
(sigtest.py + `bin/split_significant.py`) -> per contrast:
`significance_test.tsv`, `significant_objects.tsv`,
`significant_objects.bed` (BED4, score=p_adjusted — DIRECTLY consumable
as `Params.regionplot.regions` for follow-up region plots of the
significant objects; top_n knob, exposed in both config pairs, limits the
BED to the N smallest-p significant regions — BED ranks only region-parseable
rows so top-N delivers exactly N BED lines; the TSV always keeps the full
significant set), `nonsignificant_objects.tsv` (row-count audit:
sig + rest == total).
Contrasts parse from the SAME design TSV as diff (sample/group/contrast
columns); node.py writes the list into `Params.mods.contrasts` because
the module's `_result` panel and the sigtest rule expand it at parse
time. Gate: `Params.mods.enabled` (design_tsv required, falls back to
`Params.diff.design_tsv`).

KNOWN OPEN EXTENSION (discussed, not yet built): the current region axis
is FIRE peaks, but the user's stated target is TE methylation/accessibility
differences — the axis should become TE loci from the rmsk TE BED
(`genome.repeat_bed`-style file carrying family_id/class_id columns, e.g.
rheMac10_rmsk_TE.lifted.bed for Mmul_T2T). Design constraints agreed in
discussion: locus-level testing of millions of mostly-uncovered copies
lacks power — family-level collapse (coverage-weighted) with per-family
top loci exported for regionplot is the shape; accessibility metric needs
a second aggregation mode (MSP fibers / covering fibers) distinct from
calls-per-fiber. The long-table engine already parameterizes its region
BED, so this lands as a region_axis switch, not a new module.

## sv comparison outputs (variation/germline_sv_analysis)

- `sv_exp_specific` runs THREE sub-analyses in one invocation; each product
  dir is a DECLARED `directory()` output of that rule and registered in
  node.py: `{cmp}/repeatmasker/` (TE enrichment — deliberately NOT under
  `{cmp}/enrichment/`, which sv_exp_enrichment owns as its own directory()
  output), `{cmp}/plot/`, `{cmp}/table/`, plus the three VCF/tab files.
- TE-library config: `Params.sv.exp_specific.te_lib` points at
  `Database/Reference/famdb/<species>_te_lib.fa` (NOT Database/env/...).
  Generate or refresh a species library with
  `modules/sv/bin/utils/famdb.py -i dfam39_full.7.h5 -s <species> -o ...`.

## Config wiring

- Analysis-family modules get `indir = common/4_elements` (renamed from
  `4_raw_results`) from the subworkflow (`elements_dir` = the extract step's
  config `outdir`), NOT the old results root.
- Cross-module inputs are explicit keys whose VALUE references the producing
  module's `config["outdir"]` — never re-derived f-strings:
  `motif_dir = fiberseq_motif_config["outdir"]` (footprint),
  `quant_dir = fiberseq_quant_config["outdir"]` (diff, haplotype),
  `annot_dir = fiberseq_annotate_config["outdir"]` (diff),
  `vcf_dir = deepvariant_config["outdir"]` (hiphase),
  `indir = fiberseq_diff_config["outdir"]` (function),
  `indir/outdir = pbsv_config["outdir"]` (sv). One exception: a config
  defined LATER in the sequential Snakefile cannot be referenced earlier —
  the phased-bam dir is hoisted to `phased_dir = f"{outdir}/common/5_phased_bam"`
  and referenced by hiphase, fibertools_hap, and quant's `hap_dir`.
- Hap element BEDs live under `5_phased_bam`, so any consumer of them needs
  an explicit `hap_dir`-style key — deriving them from the elements indir
  breaks the DAG.
- `track.smk` builds its chrom-sizes input as `genome.fasta + ".fai"`; the
  subworkflow must pass BOTH `fasta` and `fai` in its genome block.
- Suffix `.fire.bed` → `.fire.bed.gz` everywhere: producer output, consumer
  input declarations (quant, coactuation), node.py target. Readers stream gz
  via `open_maybe_gzip` / `ChromSweep` (FiberlibUtil) — plain `open` on these
  paths is a bug.
- Bigwig conversion deletes the bedGraph intermediate on success
  (`fiberseq_track.py to_bigwig`); a track dir holding multi-GB
  `*.bedGraph` files next to their `*.bw` is a pre-cleanup run.

## Out-of-tree (non-pipeline) locations

- Manual analysis dirs → sibling dir outside the output tree (e.g.
  `../<Workflow>_manual/`).
- Regression slices → `workflow/Omics/test/data/` (realslice pattern);
  note the repo's `.gitignore` `test/` rule excludes them from version
  control by default — add a `!test/data/` negation only if the user wants
  fixtures tracked.
- Dev-test debris under tmp/ → delete outright.
- CWD-scratch leaks from containerized tools (e.g. `RM_<pid>.<date>` dirs
  at the output root) → fix the runner (`cwd=` into the rule's tmp dir),
  then delete the leaked dirs during migration; they are never artifacts.
