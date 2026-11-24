# Fiber-seq downstream analysis (Omics repo)

Reference for writing analysis scripts over fibertools `ft extract` products:
which marks exist, the file semantics, where to run, and the per-project
data-readiness audit that decides which biology questions a project can
answer today. Implementation homes: `modules/fiberseq/` (rule family),
`modules/fibertools/bin/` (extract/plot helpers), `src/fiberseq/` (analysis
scripts), shared library `src/common/util/FiberlibUtil.py` (BED12 parsing,
ChromSweep, block_signal).

## What the pipeline produces — and what it cannot

Per sample under `common/4_elements/<sample_id>/` (renamed from
`4_raw_results`; see the omics-output-layout skill's
`fiberseq-layout-contract.md` for the full canonical-path table):
`m6a.bed.gz` (6mA), `cpg.bed.gz` (5mC), `msp.bed.gz` (accessibility),
`nuc.bed.gz` (nucleosomes), `fire_peaks.bed`, `fire_fdr_table.tsv`,
`fire.bed.gz` (bgzip+tabix), `qc.tsv`, plus
`common/3_align_bam/<sample>/<sample>.fiberseq.fire.sorted.bam` (the ONLY
sorted BAM) and `common/5_phased_bam/<sample>/` holding phased BAM +
`hap1`/`hap2` BAMs AND their per-haplotype element BEDs.

- **5hmC is NOT among them.** fibertools predicts 6mA and mCpG only; a
  5hmC request needs PacBio kinetics-based calling (or ONT + Remora), not
  another script over fire outputs — state this at the plan stage instead
  of discovering it mid-implementation.

## BED12 semantics

- BED12 semantics apply to the FOUR element channels (m6a/msp/nuc/cpg):
  one row per FIBER; the name column is the read name; each block is one
  element call. Per-fiber metrics (e.g. m6a ratio) come from grouping
  blocks by name.
- fibertools-rs (v0.13.1) writes the FIRST and LAST blocks of each BED12
  record as sentinels (first size 0, last size 1) — only interior blocks
  are real calls. Drop the two edge blocks UNIFORMLY across channels even
  when the first block looks like a real call (nuc blocks have real-sized
  sentinels too); filter by position in the list, never by size
  (reference implementation: `modules/fibertools/bin/distributed_plot.py`).
- **`fire.bed.gz` is NOT BED12 and carries NO usable per-row
  significance**: bed9+ rows (`chrom start end read_name score ...
  blockCount=1 blockSizes=UNK`) are MSP intervals verbatim (verified
  row-for-row against msp.bed.gz blocks; the score column is degenerate —
  and this contradicts `ft fire --extract --help`, which claims "just FIRE
  elements": trust the data, not the help text),
  so filtering "significant FIREs" from this file is impossible — any
  per-bin FIRE overlay built from it silently reproduces the MSP channel
  exactly. Filter at the PEAK level instead: `fire_peaks.bed` col5 = FDR
  (FDR<=0.1 <=> score>=15.32, resolved through the
  `fire_fdr_table.tsv` threshold->FDR mapping), and a per-fiber FIRE
  feature = the fiber's MSP blocks INTERSECTED with FDR-passing peaks
  (`modules/fibercluster/bin/fiber_cluster.py`). fire.bed.gz is
  tabix-indexed (the only one), but the four BED12 channels have no index,
  so region extraction streams each file ONCE with a multi-region overlap
  filter (`modules/fiberseq/bin/utils/element_subset.py`,
  `modules/fibercluster/bin/fiber_cluster.py`) — cost is per file, not per
  region.
- `qc.tsv` is a full statistic/value/count DISTRIBUTION dump (tens of MB
  uncompressed). Extract one statistic with `grep '^<statistic>\t'` — never
  cat it into a terminal or read it whole.

## Runtime environments (no host conda env has the stack)

| SIF | carries | use for |
| --- | --- | --- |
| `fiberseq.sif` | numpy/pandas/scipy/matplotlib/pysam + ucsc-bedgraphtobigwig; NO h5py/anndata/seaborn/pyBigWig | all bed/bam analysis scripts |
| `deeptools.sif` | deeptools + pyBigWig + matplotlib + numpy (NO pygenometracks) | building/inspecting bigWigs, pyBigWig access |
| `scanpy.sif` | anndata/h5py/scanpy | reading scRNA h5ads (probe with `backed='r'`) |
| `gtfbuild.sif` | minimap2/paftools.js/liftoff | WGA / TE-BED projection |
| `centromere.sif` | RepeatMasker/hifiasm | satellite annotation (FamDB gate applies) |
| `decoil.sif` | decoil + python | ecDNA reconstruction |

All apptainer runs need `--bind /data/16T:/data/16T` (explicit src:dst).
Import-probe a SIF before wiring a rule to it — an env yaml's name
certifies nothing about its python deps (fiberseq.yaml ships no pyBigWig
though it produces bigWigs via the UCSC binary). For an engine absent from
every SIF (e.g. pyGenomeTracks), confirm the registry has it
(`mamba search -c bioconda -c conda-forge <pkg> --json` — bioconda carries
pygenometracks 0.1–3.9) and plan a new yaml + SIF + config env-map key.

## Contig naming — the #1 silent join failure

Fiber-seq beds carry the ALIGNMENT reference's sequence names verbatim
(Mmul_T2T: `NC_133406.1`..`NC_133427.1`; mouse T2T: `CM166248.1`..`CM166269.1`),
while annotation sources use their own scheme (Mmul_10/Ensembl: `1`..`X`;
rmsk TE beds: chr-prefixed). Before wiring ANY annotation into an analysis,
grep the first data column of a sample bed and of the annotation bed and
confirm they match — otherwise project/rename first (gtfbuild WGA route,
see `references/annotation-projection.md`) or every join silently returns
zero overlaps.

## Visualization capability map (what exists vs what a request asks for)

`common/4_elements` BEDs feed two track producers:
`fiberseq_analysis/track/<s>/<s>.accessibility.bw` + `.m6a_density.bw`
(`modules/fiberseq/track`, BED12 → binned bedGraph → bigWig) and
`common/6_coverage_bw/<s>/<s>.coverage.bw` (deeptools bamCoverage, CPM).
`modules/track` only WRITES browser surfaces (UCSC track lines / IGV.js
HTML) over existing bigWigs; deeptools_heatmap is genome-wide enrichment,
not region browsing. Map any visualization request against this list
FIRST so the plan states the gap as producer-side vs consumer-side.

**Fiber-seq region plots: the native path is `ft pileup`, not bigwigs.**
A region-view request ("看看这些 locus 的可及性") gets answered from the
fiberseq BAM directly, not by stacking pre-aggregated bigwigs — bigwig
stacking was tried and rejected on sight (uniform color, per-track
autoshcale misleading, and it averages away the per-fiber signal that IS
the assay). The community tools (fiberseq.github.io): `ft pileup`
(batch, per-base) and FiberBrowser (interactive, single-molecule — not
batchable). Working invocation, verified on 83 GB BAMs:

```
apptainer exec --bind /data/16T:/data/16T <fibertools.sif> \
  ft pileup <3_align_bam>/<s>.fiberseq.fire.sorted.bam \
  -b regions.bed -m -c --fiber-coverage -o pileup.tsv
```

- MUST be the SORTED+indexed BAM (`common/3_align_bam/<s>/…sorted.bam`
  + `.bai`); the `2_fiberseq_bam` unsorted `.fire.bam` dies with
  `BamInvalidIndex`. Never copy the BAM to scratch (tens of GB, minutes) —
  the indexed jump-read works in place through the bind.
- Cost: ~1–2 min per locus per sample (index seek over a huge BAM);
  budget parallelism accordingly (25 loci × 2 samples ≈ hour serial).
- Output header line starts with `#` — `pd.read_csv(comment="#")`
  silently drops the header too; read with `skiprows=1` + explicit
  names (`chrom start end coverage fire_coverage score nuc_coverage
  msp_coverage m6a_coverage cpg_coverage`), merge samples on
  (chrom,start,end).

**Semantics gates for what goes on a region figure:** m6A in fiber-seq is
an ARTIFICIAL methyltransferase tag marking ACCESSIBLE chromatin — it is
an accessibility readout, not a detected natural modification; say so
rather than calling it "methylation". 5mC must NOT be drawn as a density
track: CpG calls are discrete and the analysis unit is a per-locus
per-fiber aggregate — a smoothed track implies a continuous signal that
does not exist. Accessibility (MSP), nucleosome, FIRE and coverage are
the trackable per-base quantities; 5mC belongs in the statistical
tables/boxplots, not on tracks. When wiring a NEW consumer of analysis
outputs into a plotting module, render ONE real sample first and show it
for approval before wiring the batch (user gates integration on the
look).

**Single-molecule cluster figure style (user-specified, final):**
`modules/fibercluster/bin/fiber_cluster.py` + its README are the reference
implementation. fiberbrowser/paper Fig 2H palette and geometry ONLY
(fiberbrowser's palette constants, black molecule line, purple linker
rects, tiered FIRE MSP rects) — NO self-invented palettes, NO binary
heatmaps (rejected as 晃眼), NO figure title, NO panel frame except the
coordinate axis, NO text inside plot areas, NO cluster separator lines
(cluster identity = tab10-tinted brackets + labels, slot c matching the
cross-locus overview figure). Counts live in labels (cluster n +
per-sample sub-stack boxes). Summary panels duplicating the rows (bars,
whole-region aggregate line tracks) are rejected as 多余; the ONE accepted
side panel is the per-cluster right sub-plot profile column (per-bin
nuc/open/FIRE fractions, each profile y-spanning exactly its cluster's
rows via the shared row coordinate system, channels optional). Figure
designs get discussed with the user before implementation. Vision-check
the render for overlaps before delivering (layout QA only).

## Data-readiness audit (run BEFORE answering a question list)

For each project, check existence AND nonzero content of: fire.sorted.bam
(+bai), the four bed.gz, fire_peaks, hap1/hap2, SV VCFs (deepvariant/pbsv),
phased VCF, a TE annotation for THAT assembly, a censat bed, and the
reference .fai for special contigs:

- **MT contig:** mouse T2T has one (`CM166269.1`); Mmul_T2T has NO
  mitochondrial contig (22 sequences, chr1-20/X/Y only) — mitochondrial
  methylation/accessibility is impossible on that reference without
  re-alignment to an MT-augmented fasta. Read the .fai / `grep '^>'` before
  promising mito analyses.
- **Variant-dependent questions** (circos, TE translocation counts) need a
  per-sample VCF; projects without SV/variant calling have nothing to plot
  — name the calling run as the prerequisite rather than proposing plots.
- Delivered third-party outputs (e.g. decoil ecDNA reconstructions) can be
  header-only when their filters exclude everything — check row counts
  before designing "what composes the circles" analyses on them.

## Cross-modality matching (fiber-seq x scRNA)

Fiber-seq is bulk per molecule; there are no shared barcodes with scRNA.
"Match the two" = co-localization, implemented as:

- **TE-family level:** fiber accessibility (MSP >= 50 bp proportion — the
  metric used by `modules/fiberseq/censat`, Nat Genet 2025), 5mC, and 6mA
  per TE family vs scTE expression per cell type.
- **Gene level:** promoter FIRE peak signal vs per-cell-type expression.
- **Fiber-pattern clustering (chromatin-state subpopulations):** at
  scRNA-defined marker-gene TSS windows, binarize each fiber's MSP pattern
  into fixed bins, cluster fibers (hierarchical / Hamming works well), and
  read per-cluster proportions per sample as fractions of chromatin
  states; attribute fiber CLASSES to cell types probabilistically from
  which marker loci they are open at. Representation matters more than
  the algorithm: window to the regulatory element itself (TSS +/- 2-3 kb)
  and binarize presence-style (any MSP >= 10 bp per bin) — a full
  gene-window (~10 kb) binary Hamming run with forced k degenerates into
  one dominant blob plus 1-2 outlier fibers, because distributed MSP noise
  swamps the local regulatory state. scipy
  `fcluster(..., criterion='maxclust')` can return FEWER than k clusters
  when patterns tie (e.g. a region with no FDR-passing peaks gives every
  fiber the all-zero vector) — degrade to the actual cluster count with a
  warning and still write the tables/figure instead of failing the region.
  Before claiming clusters map to cell types, cross-check the per-fiber
  regulatory-state fraction (e.g. TSS-bin open) against the scRNA
  cell-type proportions for the marker's type. The dominant cluster axis
  is often the SAMPLE itself (library-level regulatory difference or
  batch) rather than any cell state: rule out density artifacts first by
  comparing per-sample m6A/A and MSP-per-kb (count-weighted means over
  the qc.tsv value/count distributions), and under n=1 per group report
  cluster x sample tables as descriptive only.
  (engine:
  `modules/fibercluster/bin/fiber_cluster.py`; run it in `fiberseq.sif`,
  whose scipy `kmeans2` takes no `seed` kwarg — seed via
  `np.random.seed()` first). Interpretation limits, state them in any
  report: a fiber is ONE allele of ONE cell and carries NO barcode, so
  clusters are chromatin-state subpopulations, never identified cell types
  — the same pattern may reflect cell-type mixtures, same-type state
  differences, or haplotype. True per-cell resolution requires sorted
  nuclei before library prep (NeuN-style FACS — how the brain Fiber-seq
  methods paper got cell-type split; its "clustering" is k-means on PEAKS,
  not fibers) or a barcoded single-cell Fiber-seq protocol; no analysis
  over bulk fibers recovers cell identity.
- **scTE h5ad layout** (scanpy auto output): TE features live in
  `adata.raw` with `var['gene_type'] == 'TE'` and `family_id`/`class_id`
  columns; `obs` carries `sample_id` and `cell_type`.
- **Pair by sample_id tokens, and verify ID correspondence with the user**
  — sequencing IDs across modalities can differ by a single digit and refer
  to different donors; a near-match is not a match. When the user confirms
  a mismatch (different animals of the SAME biological state), pairing is
  state/group level only — never donor-level — and with one donor per
  state the state effect is donor-confounded: report as descriptive.

## TE methylation/accessibility axis (modules/fiberseq/mods)

`Params.fiberseq_mods.region_axis=te` tests TE methylation per contrast
over the rmsk TE BED (`genome.repeat_bed`; e.g. Mmul_T2T ships
`rheMac10_rmsk_TE.lifted.bed`, ~4.3M loci, col4=subfamily, col7=family,
col8=class, NOT coordinate-sorted — engines auto-sort a cached copy under
tmp_dir). The header still says `region_axis=te` in old docs but the
config shape is the DISCRIMINANT object (below). Design decided with the
user, binding for this class:

- **The LOCUS is the statistical unit.** The long table
  (`mods/te_<mod>_long.tsv`) carries ONE ROW PER covered locus x sample
  with subfamily/family/class annotation columns plus sample/group/value;
  sigtest's `-f` picks the tested level, so a group's n is its covered-locus
count (thousands) — the test works even with one biological replicate per
group (n=sample would be mathematically untestable). te_modification.py
once swept ~50 min for 4.3M loci x 2 samples; BOTH levels ride in that one
table, never re-sweep to switch.
- **te_levels (list, default [subfamily, family])** lives in
  `Params.sigtest` — knobs live with their CONSUMER (the module whose
  feature column they select), not with the data producer; node.py expands
each group pair x level into a sigtest contrast named `<contrast>.<level>`
(e.g. `youth_vs_aged.subfamily`) and fills
  `Params.sigtest.feature_col_by_contrast` accordingly — results for all
  levels coexist under `sigtest/<contrast>.<level>/`, and the mods
  POSTPROCESS products (significant_objects.* / top_loci.*) live in the
  SAME sigtest/<contrast>.<level>/ directory (classified by their DATA,
  sigtest results, not by the producing module — 2026-11 定案).
  Per-feature significance figures: ONE FIGURE per feature under
  `sigtest/<contrast>.<level>/significance_bars/` — DISTRIBUTION style
  (house `boxplot.py::plot_comparison` vendored into sigtest/bin: box +
  jitter + stars/p + effect size + test name + Mean/SD), tracked by a
  `significance_bars.done` marker in the rule's output; an all-in
  overview figure is gated behind a feature-count threshold. Render
  workers consume the results TABLE rows (never re-test; skipped
  features produce no figure).
  `Params.fiberseq_mods.region_axis` is a
  DISCRIMINANT object `{default, options}` (genome-isomorphic; flat
  strings are REJECTED at parse time — no compat branch, user-mandated):
  axis-specific params ride inside their options
  entry — te: min_fibers/loci_top_n; fire_peaks: metric/top_n (top_n trims
  the significant BED by p; the BED itself is fire_peaks-ONLY — te features
  are names with no coordinates, so the split rule declares it empty on
  the te axis and significant families live in significant_objects.tsv
  alone). sigtest figure output is
  `Params.sigtest.plot.formats` (list; [] = no figure — absorbs the old
  no_plot boolean; one output file per format).
- mods.smk's global scope follows the house rule "wiring only" (see
  module-house-rules.md): config header + directive-derived names
  (`region_axis`/`mod_type`/`te_axis`, config-native names) + input
  functions; NO config-shape assertions (schema/node.py own that — the
  module reads the discriminant with `or {}` default-fallback, no raise)
  and NO helper functions. Engine CLIs (`te_modification.py
  --group-samples`, `te_top_loci.py --groups`) consume the config-native
  JSON dict via `json.dumps` — no `g:s1+s2` string formats anywhere.
  sigtest's testing/plotting code is vendored from
  `src/common/statistics_plot/Python/{statistical_test,bar_significance,
  boxplot}.py` (see module-house-rules.md "house scripts"), keeping only
  orchestration, multi-testing correction, and per-feature figure
  sharding locally. Plot formats ride in `Params.sigtest.plot`
  (`{formats: [..], ylabel: ..}`); sv.sif is sigtest's container and
  carries seaborn (needed by the vendored boxplot).
- **Locus-level p-values are still out of reach** (each locus gives one
  value per sample); the subfamily/family p-value is the statistical
  assertion, and `te_top_loci.py` ranks loci within significant groups by
  |group mean diff| into `top_loci.bed` — a browsing shortlist for
  regionplot, never "significant loci". mods' split/top-loci rules consume
  sigtest's `significance_test.tsv` (file interface:
  `Params.sigtest.sigtest_table`; node.py mirrors `groups_by_contrast`
  into BOTH Params blocks — mods' top_loci rule reads its own copy).
- **Coverage gate:** per-locus m6A(or CpG) calls / MSP covering fibers;
  loci under `min_fibers` (default 3) are excluded from that sample's rows
  (not zero-filled). Region-axis engines take ANY sorted BED as
  `--peaks`-style anchors — reusing them for a new axis is config, not new
code.
- te_modification.py writers join the loci list and per-sample value
  lists BY INDEX — every read must parse the SAME (sorted) BED copy; the
  original BED is often unsorted and the engine swaps in a sorted copy
  mid-run (index mismatch scrambled coordinates vs values once).
- The same axes question generalizes: before building any group-level
  aggregation, confirm the REGION AXIS is the user's object of interest
  (their words name it: "转座子的甲基化" ⇒ TE loci, not FIRE peaks).

## SV comparison outputs (germline_sv_analysis tree)

The sv module (`modules/sv`) produces, per comparison under
`variation/germline_sv_analysis/<comparison>/`:
`<comparison>_merged.vcf` (SURVIVOR merge of pbsv calls, control samples
first so SUPP_VEC `10`=ctrl-only / `01`=exp-only / `11`=shared;
bcftools-sorted so downstream tools accept it), `<comparison>_only.vcf`,
`<comparison>_annotated.tab` (VEP custom-GTF tab: header line starts
`#Uploaded_variation`, SYMBOL/IMPACT columns — parse by locating that
header, not by skipping a fixed line count), `repeatmasker/` (TE-subfamily
enrichment over extracted INS sequences), `plot/`, `table/`, `enrichment/`
(gseapy route, human/mouse only), `circos/`, plus `sv_go/<comparison>/`
(clusterProfiler route — the ONLY macaque-capable GO/KEGG engine, gated by
`Params.function.sv_go`). MEI/transposition analysis over the merged VCF
lives in `modules/sv/bin/mei_analysis.py` (workflow, TE-bucket config semantics
and mouse MERVL nomenclature, expected
fingerprint miss rates, insertion dating by divergence clock with its
somatic-resolution limits, and the n=1 polymorphism interpretation trap:
snakemake-run-triage skill, `references/mei-long-read-analysis.md`).
