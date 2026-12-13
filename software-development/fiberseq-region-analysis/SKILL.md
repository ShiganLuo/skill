---
name: fiberseq-region-analysis
description: Use when comparing Fiber-seq signals across region classes.
version: 1.2.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [fiberseq, telomere, centromere, repeatmasker, region-analysis, omics]
    category: software-development
    related_skills: [omics-output-layout, omics-script-engineering, partial-data-testing, workflow-container-runtime]
---

# Fiber-seq Region-Class Modification Analysis

Compare modification landscapes (m6A, mCpG, accessibility, nucleosome
occupancy, FIRE) over genome region classes (telomere, subtelomere,
centromeric satellite arrays, ...) between sample groups of a Fiber-seq
project. Engine scripts live in
`/data/16T/luosg/workflow/Omics/modules/fiberseq/bin/utils/`
(`region_build.py`, `element_subset.py`, `region_mod_compare.py`) and in
`modules/fiberseq/bin/` + `modules/telomere/bin/` + `modules/regionplot/bin/`;
follow them instead of writing new quant code.

## When to Use

- Any request to quantify Fiber-seq modifications (m6A/mCpG/accessibility/
  nucleosome/FIRE) over telomere, centromere, satellite, or other named
  region classes and compare sample groups (e.g. "看下端粒/着丝区域各种修饰
  在不同分组样本上的差异").
- Building telomere-tract / satellite-array region sets for a genome that
  lacks them.
- Auditing an existing Fiber-seq output tree against the project's
  analysis goals ("盘点一下现在的情况"): read the latest run log for
  done-vs-stuck steps, inventory each analysis family dir, classify
  channels as real vs predicted and comparisons as structurally sound vs
  broken (shared-feature counts, NA rates in matrices), then report
  assets-vs-goal and the concrete decision points needing user sign-off —
  before proposing any config edit.
- Answering locus-level questions about an existing Fiber-seq/fiberbrowser
  output ("这张图说明了什么", "这个区域有基因吗"): read the plot per
  references/fiberbrowser-plot-reading.md and check gene context from the
  LOCAL reference annotation (see Locus questions below).
- Triage SV/MEI event tables for candidate genes ("mei_events.tsv 里有和
  基因组稳定性关系密切的基因吗") or generate fiberbrowser figures for
  candidate loci — see "Candidate-locus fiberbrowser runs",
  references/mei-sv-variant-verification.md, and the curated gene set in
  references/genome-stability-genes.md.
- Quantifying accessibility/methylation AT TE insertion sites (MEI events)
  or any event-locus set ("TE插入位点,染色质开放性如何?DNA甲基化如何?"):
  window each breakpoint ±250bp -> te_modification.py (m6a + cpg) /
  quant_matrix.py per sample + a per-aligned-base normalization pass, then
  compare against matched random windows AND paired carrier-vs-empty-site
  within the same loci. Working recipe + scripts:
  `fiberseq_analysis/mei_mod/` (build_mei_regions.py, norm_aligned_bases.py,
  cpg_sites.py, aggregate.py, old_new_compare.py). Note the inserted
  sequence itself is CIGAR I and absent from reference-coordinate element
  BEDs — only the flanking reference context is measurable.
- Haplotype-bias analysis: testing hap1 vs hap2 (allele-specific)
  presence/density over a phased sample's per-haplotype element BEDs
  ("这个 haplotype 目录能看出什么", haplotype_diff re-runs): block-level
  molecule counting, dual region axes, per-region Fisher + BH with QC
  invariants. Working recipe + scripts: `fiberseq_analysis/haplotype/`.
  Workflow, QC gates and deliverable spec: references/haplotype-bias-analysis.md

## Always-on rules

- **Add-only output trees.** When running analyses inside an existing
  results tree, create only new files/dirs; never delete or overwrite
  existing results. You may clean up only files you created yourself.
  Regenerable intermediates (RepeatMasker output, element subsets) go under
  `<OUTDIR>/tmp/<analysis_name>/`, never into deliverable dirs.
- **One final deliverable dir, no version suffixes.** Pilot iterations must
  not leave `*_v2`-style sibling analysis dirs at handoff — the user cannot
  tell which is current. Keep only the final run under the unsuffixed
  analysis name (deleting your own superseded runs is allowed by the
  add-only rule), sync every README/doc path to the final name, and purge
  stale run artifacts inside kept dirs (e.g. a leftover `*_failed.txt` from
  a pre-fix run whose regions now succeed). Parameter-sweep run dirs
  (per-setting engine outputs) are process artifacts: curate them into a
  `figures/ + summary/ + sensitivity/` package and delete the run dirs at
  the end of the batch chain (regenerable from the README commands) — the
  user repeatedly rejects leftover subdirs ("多余的子目录怎么还没删除").
- **Reuse the module engines verbatim** (quant_matrix.py, censat_profile.py,
  scan_assembly_telomere.py, regionplot.py) via their CLI; session glue goes
  to `modules/<m>/bin/utils/` per omics-output-layout's ad-hoc rule,
  deliverables to a named dir under the analysis family root
  (`fiberseq_analysis/<analysis>/`) with a Chinese README that documents
  region definitions, metrics, and exact reproduce commands (`commands.sh`).
- **n=1 per group means descriptive comparison only**: diff/log2fc, per-region
  scatter, class means. Any across-region test (Wilcoxon signed-rank) must be
  labeled region-level consistency, never sample-level significance — state
  this in the table header and README. Report the effect size (mean/median
  paired diff) beside every region-level p — a sub-percent consistent shift
  is not a sample-level effect — and a signal seen in only one of several
  individuals is reported as non-replicated and excluded from conclusions. A private-event catalog between two
  unrelated individuals IS a polymorphism catalog: before follow-up, screen
  somatic mosaicism by allele fraction, and when the catalog's SIZE is
  questioned prove the polymorphism interpretation with the supp_vec-width /
  group-symmetry / exon-depletion / family-quality checks there
  (references/mei-sv-variant-verification.md),
  and when germline-level comparisons yield only polymorphism and
  normalization artifacts, pivot to single-molecule-specific signals
  (mosaic burden, per-fiber epigenetic variance, telomere tract length from
  reads) instead of digging deeper into mean comparisons.
  The curated shortlist is in references/genome-stability-genes.md
- **Headline metrics depend on region scale AND input semantics.**
  Fiber-presence fractions (percent_accessible / nuc_occupancy / fire_frac)
  saturate near 1 whenever the region is much longer than a fiber — and
  degenerate to EXACTLY 1 on any input where presence is judged by record
  span instead of the calls inside the record (ft extract BED12 is one
  record per alignment with real calls in interior blocks, so span-overlap
  presence ≡ coverage even on sub-kb regions). Check for identity values
  (percent_accessible == 1.0 in ~100% of rows) before trusting an engine
  presence metric; if degenerate, recount presence at block level per
  molecule (references/haplotype-bias-analysis.md) instead of rerunning the
  same engine. For kb–Mb region classes compare
  `m6a_per_fiber`, `mcpg` (marks/kb) and `msp_pooled_frac` instead, and
  always carry `n_fibers` — classes with sparse unique mapping (telomeric
  tracts: ~2 fibers/region) are noise, say so in the report. **These mark-density metrics are NOT normalized by coverage or fiber span** (`mcpg` = marks/region-kb, `m6a_per_fiber` = marks per covering fiber): where one sample has fewer spanning fibers — often because the other carries a structural gap there — the deeper side shows inflated "hyper" signal (a 3.4x "hypermethylation" collapsed to 0.94x after per-aligned-base normalization). Before claiming any group difference in mark density, recompute marks per ALIGNED BASE and report the fiber-count ratio (recipe: references/mod-density-verification.md); an effect that vanishes after normalization is a depth artifact and its paired region-level p-value goes with it.
- **Fiber-seq chemistry: 6mA is the ACCESSIBILITY mark, not a native
  modification.** The assay treats nuclei with the Hia5 adenine
  methyltransferase, which deposits m6A on adenines in OPEN chromatin
  (nucleosome-free linker / regulatory DNA); SMRT kinetics read it out.
  So "m6A 不是真实修饰" means NOT ENDOGENOUS — it is the enzyme-deposited
  accessibility footprint (user: 6mA 代表开放区域，技术用专门的酶处理).
  Always interpret m6A metrics (m6a_per_fiber, m6A density) as CHROMATIN
  ACCESSIBILITY; never call it a DNA modification and never discard it as
  noise. m5CpG is the only native methylation channel; MSP/nuc/FIRE derive
  from the same accessibility footprint.
- **Define every derived statistic before citing a single number.** State
  its formula, denominator, expected value under each biological model
  (e.g. carrier molecule fraction: germline het ≈0.5, hom ≈1.0,
  heterozygous clone in fraction f of cells ≈ f/2), and the sampling error;
  name the quantity precisely ("carrier molecule fraction", not "AF" —
  population allele frequency is undefined at n=2 individuals). An
  undefined or misnamed statistic will be challenged and the work redone.
- **Cross-sample comparisons need a shared feature axis.** Per-sample
  peak sets barely share IDs (verified: 8 of ~312k FIRE-peak features
  present in both samples), so a peak-axis long table or merged matrix is
  per-sample by construction — one sample's matrix column is NA for the
  other's peaks — and any per-feature group test dies with "all features
  skipped". For cross-sample work use one fixed region BED quantified per
  sample (censat_profile/quant_matrix) or a family-level collapse
  (te_modification.py --te-level subfamily|family), where features are
  shared by construction.
- **Smoke-test new analysis scripts on synthetic tables first**, then
  vision-check every deliverable figure (labels clipped? two-line title
  complete? annotations inside the axes frame? significance marks present?)
  before finalizing — per deliverable-figure-style. Vision review is LAYOUT
  QA only: vision models misread organism names, signal direction, band
  continuity, and effect sizes, so verify every data claim from the
  underlying tables or code, never from a figure description. **Conclusion write-ups are figure-backed** (user standing preference: 结论要有图片): numbered figure files (`fig1_*.png`, ...) in a `conclusion_figures/` deliverable dir, every claim citing its figure, absolute paths listed in the reply.
- **Comparative-figure layout (standing user preference)**: in two-group
  comparison figures the young/reference sample goes ON TOP and the
  aged/treated one below (fiberbrowser: `--sample-order '<young>,<aged>'`).
  A region highlight/shading band must read as ONE continuous vertical band
  across all track rows, and each annotation type is labeled once (on its
  widest instance) with vertically staggered placement when labels would
  collide — no repeated per-segment labels, no overprinting. Group-comparison
  bar charts carry mean±sd error bars and a significance bracket with stars
  over each pair (*** p<0.001, ** p<0.01, * p<0.05, ns), with the test and
  its level stated in the title; value labels use compact digits and stagger
  vertically when two bars are close; ALL annotations (brackets, stars,
  labels) stay strictly inside the axes frame — size headroom to ≥1.5× the
  tallest bar+sd.

## Procedure

0. **Inventory**: meta TSV (sample/group columns) + element BEDs in
   `common/4_elements/<s>/<s>.{m6a,nuc,msp,cpg}.bed.gz` + `.fire.bed.gz`,
   bigWigs in `fiberseq_analysis/track/` (m6a_density, accessibility) and
   `common/6_coverage_bw/` (coverage). Check element file format with magic
   bytes (`1f8b0804` = bgzip) before choosing an access strategy.
1. **Region sets** (`regions/`):
   - Telomere: `python modules/telomere/bin/scan_assembly_telomere.py --fasta
     <asm.fa> --sample_name <G> --output_dir <out> --scan_length 100000`, then
     `region_build.py telomere --scan-tsv ... --subtelomere 100000` ->
     `telomere_core` + `subtelomere` classes.
   - Centromere/satellite: extract `#Satellite` families from the species
     Dfam lib (e.g. `Database/Reference/famdb/<species>_te_lib.fa`) into a
     small `-lib`, RepeatMasker that lib over the assembly (see pitfall on
     FAMDB_DIR), then `region_build.py sat --rm-out ... --class-map
     sat_class_map.tsv --gap 10000 --min-len 1000` -> per-family classes
     (alphaSat/SST1/HSATII/GSAT/TAR1/otherSat; map by consensus-name
     substring, first match wins).
   - Centromere core: `region_build.py cen --arrays <sat_arrays.bed>
     --array-class alphaSat --flank 100000` -> `cen_core` (the dominant
     alphaSat array per chromosome = centromere candidate) + `cen_flank`
     (100kb window each side). Concatenate telomere + cen BEDs into one
     combined BED (name column = region class) for all downstream steps.
2. **Element subsets**: `element_subset.py --elements <bed.gz...> --regions
   <combined.bed> --margin 15000 --outdir <tmp> --sample <s>` per sample x
   element (parallel shell jobs). Margin must cover the widest engine window
   (censat_profile flank, default 10kb).
3. **Quantify** per sample: `quant_matrix.py run -p <combined.bed> -s msp -u
   nuc -a m6a -f fire -o quant/<s> --sample <s>` (percent_accessible,
   nuc_occupancy, m6a_per_fiber, fire_frac, n_fibers) and
   `censat_profile.py -r <combined.bed> -s msp -u nuc -c cpg -o profile/<s>
   --sample <s>` (mcpg per kb, msp_pooled_frac, +/-10kb class profiles + PDF).
4. **Group compare**: `region_mod_compare.py --meta <meta> --quant
   <s>=<region_quant.tsv> --regions-tsv <s>=<censat_regions.tsv>
   --profile-tsv <s>=<censat_profile.tsv> --g1 <ref> --g2 <treat>` ->
   `compare/{region_diff.tsv,class_diff.tsv,fig_class_metrics,
   fig_region_scatter,fig_profiles_accessibility,fig_profiles_mcpg}`.
5. **Track panels**: `apptainer exec --bind /data/16T
   /data/16T/Database/env/regionplot/regionplot.sif python
   modules/regionplot/bin/regionplot.py -r panels.bed --panel <name> -t
   track_table_<signal>.tsv -g group_map.tsv -o track/<panel>/<signal>
   --formats png svg`. One signal type per invocation; 2-3 representative
   panels per region class (region = telomere window or satellite array
   span), signals = m6a_density + accessibility.
6. Fill the README results section (class-level diffs, standout regions,
   caveats), keep `commands.sh` as the run receipt.

## Locus questions (fiberbrowser figures, gene context)

For "这张图说明了什么" / "这个区域有基因吗" on a fiberbrowser output dir:

1. Take the locus and samples from the run script `fiberbrowser.sh` in the
   output dir (`--locus 'chr:start-end|name'`, `--sample-sams`,
   `--sample-group-dict`) — never re-derive coordinates from the image.
2. Interpret the figure per `references/fiberbrowser-plot-reading.md`.
3. Gene context from the LOCAL reference annotation:
   `/data/16T/Database/Reference/<species>/<source>/<asm>/*.gtf` (e.g.
   mulatta: `NCBI/Mmul_T2T/GCF_049350105.2_T2T-MMU8v2.0_genomic.gtf`).
   Confirm the GTF contains the locus contig first, then one awk pass for
   overlapping genes and one for the nearest flanking genes each side:
   ```bash
   awk -F'\t' '$1=="<chr>" && $3=="gene" && $4<=<end> && $5>=<start>' <ref.gtf>
   awk -F'\t' '$1=="<chr>" && $3=="gene" && $5>=<start-1Mb> && $4<=<end+1Mb>' <ref.gtf> | sort -k4,4n
   ```
   Report gene name/biotype/strand, or gene-desert with the distance to the
   nearest gene each side. Distinguish repeat-derived FIRE (RE/P) from gene
   promoters in the answer.

## Candidate-locus fiberbrowser runs

To render new loci (variant follow-up, MEI/SV candidates) mirroring an
existing run: copy `--sample-sams` / `--sample-group-dict` JSONs from any
`fiberbrowser.sh`, then:

```bash
apptainer exec -B /data/16T/Database /data/16T/Database/env/fiberseq/fiberseq.sif \
  python modules/fiberbrowser/bin/fiberbrowser.py \
  --locus 'chr:start-end|name' --out-dir <outdir> \
  --sample-sams '<json>' --sample-group-dict '<json>' \
  --sample-order '<first_sample>,<second_sample>' \
  --gtf /data/16T/Database/Reference/<species>/<source>/<asm>/*.gtf \
  --zoom-center <variant_pos> --zoom-bp <bp> --max-fibers 12 --dpi 200 \
  --format png --format svg --variant plain --variant zoom
```

Run fiberbrowser through the fiberseq SIF (the module env carries pysam;
the ambient interpreter may not). The SIF binds only `/data/16T/luosg`, so
add `-B /data/16T/Database` whenever a reference file (GTF) is passed.
Also always invoke apptainer from the session root cwd (e.g.
`workdir=/data/16T/luosg`) — after a `cd` into a deep output dir, apptainer's
automatic cwd bind mounts the whole disk root at that deep path and every
other project dir vanishes inside the container (host sees them fine;
symptom: FileNotFoundError for files that plainly exist).
`--gtf` adds the gene-structure track (exon boxes, strand arrows, names;
the zoom's grey key shadow extends across it) and is expected in deliverable
figures. `--zoom-center <pos>` pins the zoom anchor (blue zoom box and its
grey key shadow) on the variant; without it the anchor falls on the best
FIRE of the representative fiber. `--sample-order` fixes the display order
top to bottom (standing preference below). Choose the locus window centered on the
variant breakpoint (~12 kb; widen to co-display a second event), and size
`--zoom-bp` to CONTAIN the feature of interest (2100 for an Alu; >=
insertion length + margin for a full-length L1, e.g. 7000). Presence/absence
of the variant is decided by the event table's supp_vec and read-level
CIGAR counts (references/mei-sv-variant-verification.md), never by the
figure.

## Pitfalls

- **Before launching any genome-scale scan, extrapolate runtime from the observed throughput of a smaller run and compare against existing aggregates.** If the extrapolation exceeds ~30 min, prefer the existing genome-wide tracks (fiberseq_analysis/track m6a_density/accessibility bigWigs, FIRE peak beds, coverage bigWigs) via interval stats (bw_signal.py pattern in fiberseq_analysis/mei_mod/) — uniform per-bp metric across region sets, cross-set comparisons in minutes. Full per-fiber engine scans (te_modification) are justified only when per-fiber granularity is actually consumed (e.g. carrier-vs-empty pairing) AND the locus count is manageable (~1e5, not 1e6+). A 130k-locus scan taking 2h means a 4M-locus scan is a week — do the division before launching, not after. Self-added scope (extra contrast panels) is optional: price it with existing tracks or ask the user first, never at core-deliverable cost.
- **te_modification.py `--group-samples` now takes JSON**
  (`'{"youth": ["s1"], "aged": ["s2"]}'`); old run receipts show a
  `youth:s1,aged:s2` colon format the parser now rejects.
- **Per-locus marks/aligned-bases densities break on alignment-hole loci.**
  Spanning reads whose clamped get_blocks() contribute 0 bases to a window
  (reads crossing deletion gaps/assembly gaps) yield aligned_bases=0 or tiny
  denominators -> inf / absurd marks-per-Mb outliers that destroy MEANS.
  Gate aligned_bases >= window/2 and report per-base densities as
  median±IQR; the same holes are invisible to mark BEDs (marks come from
  aligned blocks), so the raw per-fiber metric stays finite — only the
  normalized ratio explodes.
- **Carrier-vs-empty comparisons at polymorphic insertion sites need the
  baseline correction**: the two samples differ genome-wide in mark density
  (e.g. one has ~8% more m6A calls everywhere), which mimics an insertion
  effect. Subtract the same sample pair's delta measured over background
  windows from the paired per-locus delta; a symmetric corrected effect in
  both event directions = the presence of the TE, not the group label
  (mei_mod summary/carrier_effect.tsv pattern).

- **Inverted data y-axis + `transAxes` text = mirrored labels.** When rows are
  drawn with `set_ylim(n, 0)` (first row on top) but brackets/labels are placed
  via `transform=ax.transAxes`, axes fractions grow UPWARD — a naive
  `y/n` "fraction from top" places every left-margin annotation at the mirrored
  row (cluster labels swap ends, brackets point at the wrong rows). Map row
  coordinates explicitly (`(n - y) / n`) or use data coordinates. Caught only
  by pixel probes or vision QA reading labels top-to-bottom — trust those over
  code inspection when labels vs rows disagree.
- **User figure preferences for single-molecule fiber plots** (standing): the
  fiberbrowser/paper Fig 2H style ONLY (black molecule line, purple linker
  rects, FIRE MSPs tiered orange/red/dark-brown by q; palette in
  `modules/fiberbrowser/bin/fiberbrowser.py`) — no self-invented palettes, no
  binary heatmaps ("晃眼"); no figure title; no panel frame except the
  coordinate axis; no text inside plot areas; no cluster separator lines
  (cluster identity = tab10-tinted brackets + labels, slot c matching the
  cross-locus overview figure). Counts live in labels (cluster n +
  per-sample sub-stack boxes), not in extra summary panels — summary bars
  over the same rows and whole-region aggregate line tracks are rejected as
  多余. The ONE accepted side panel: a per-cluster right sub-plot profile
  column (per-bin nuc/open/FIRE fractions, each profile y-spanning exactly
  its cluster's rows, channels optional via CLI flag). Prototype figure
  designs must be discussed before implementation ("设计问题先探讨,不要
  急着修改").

- **The zoom row does not center on your variant by default.** fiberbrowser
  anchors the zoom on the most significant FIRE region of the representative
  fiber (locus midpoint only when no FIRE exists) — a variant outside that
  window vanishes from the zoom. Pass `--zoom-center <pos>` to pin the
  anchor (blue box + grey key shadow = its central 1/3) on the variant, or
  center the locus window on it; either way size --zoom-bp to contain the
  feature. Never use an arithmetic window midpoint as the anchor — midpoints
  can fall inside deletions/assembly gaps and yield an EMPTY zoom row (the
  tool warns when the chosen anchor has zero read coverage).
- **A region highlight drawn per subplot row reads as dashes, not a band.**
  Per-axes `axvspan` copies break at inter-row whitespace gaps and hide
  behind opaque track blocks; draw ONE figure-coordinate translucent
  rectangle (alpha ~0.3, zorder above the axes) spanning the full track
  stack instead — applies to any hand-rolled multi-row track figure.
- **NCBI GFF/feature_table for T2T assemblies usually carry NO structural
  centromere/telomere features** (only genes named CENP/TERF...). Check, then
  build regions from sequence (steps above) instead of waiting on an
  annotation download.
- **RepeatMasker 4.2.x aborts at startup with `Could not execute famdb.py`
  even when `-lib` is given**: the perl wrapper calls `famdb.py info` whenever
  `$FAMDB_DIR` is non-empty, and a Dfam-3.9 h5 (format 2.0) is unreadable by
  bundled famdb.py 3.0.0. Run as `env FAMDB_DIR= apptainer exec ...
  RepeatMasker -lib <lib> ...` — an empty FAMDB_DIR skips the DB machinery
  entirely and `-lib` makes the DB unnecessary.
- **A satellite-only custom lib makes RepeatMasker fast** (minutes to ~2h on
  a T2T genome vs ~8h for a full species library) and is enough for array
  annotation; reuse the species `*_te_lib.fa` rather than re-scanning FamDB.
- **Unfiltered satellite classes smear into junk regions.** Low-complexity
  satellite families (BSR/LSAU/SAR ...) match megabases genome-wide, and
  gap-clustering merges those hits into giant fake "arrays"; never use the
  unfiltered / `otherSat` arrays as analysis regions — restrict regions to
  the dominant per-chromosome centromeric class (alphaSat, SST1) via
  `region_build.py cen`, and keep the full arrays BED only as an annotation
  deliverable.
- **Check engine allocations before feeding Mb-scale regions**: anything
  sized region_length x records (one mask array per fiber over the region
  core is the classic shape) explodes memory on megabase regions; rewrite as
  interval union / difference array (O(window) state) and prove numeric
  equivalence against the old implementation on randomized inputs in the
  same run before swapping (see omics-script-engineering).
- **When class-averaging binned profiles across regions, aggregate by
  position->values dict (linear)**: per-position `np.where` matching across
  curves is O(n^2) and hangs on 34k-bin megabase regions.
- **ft extract BED12 = one record per ALIGNMENT; real calls are the
  interior blocks.** The first block has size 0 and the last size 1 —
  fibertools-rs sentinel blocks; count calls from `blocks[1:-1]` only.
  Split/supplementary alignments repeat the read name (~1.4% of molecules),
  so presence counts must de-duplicate by read name (one molecule counts at
  most once per region) while call counts count every block (the split
  records are real distinct call sets). Judging presence by the record's
  span marks every covering molecule "present" — degenerate metrics and
  Fisher tests that can never fire.
- **Attribute pooled-BAM signals (FIRE calls) to haplotypes only within the
  region's spanning-molecule set.** Read-name assignment from pooled output
  pulls in molecules whose alignment AT THAT LOCUS is absent from the
  phased hap BEDs (the name appears at other loci), inflating the signal
  count above the region's molecule count — scipy fisher_exact then raises
  "All values must be nonnegative". Intersect at add time (x ≤ n per region
  per metric) and verify that invariant on the output table before testing.
- **Per-region p-values over millions of regions: stream and array, never
  dict.** Holding region rows or id→index dicts for >5M regions exceeds the
  ~4GB worker cgroup; stream the table twice (once to test, once to write),
  keep numeric columns in numpy arrays, and map row ids with a numpy int64
  lookup array (`lut[lid] = k`). Price scipy fisher_exact at ~75 µs/call
  before choosing region axes: two 5.5M-window metrics ≈ 45 min sequential.
- **Element subset extraction must de-duplicate by (chrom,start,end,name)**:
  a long fiber record can overlap two disjoint query intervals, and a
  duplicated record double-counts its m6A blocks / mCpG marks in the engines
  (fiber-level counts like n_fibers survive via set(names), block counts do
  not). Also merge query intervals before filtering.
- **Subset-feeding is exactly equivalent to whole-file streaming**
  (quant_matrix/censat_profile re-filter per anchor window), but only if the
  extraction margin covers the engine's widest window (region +/- flank).
  Keep subset output in input order — ChromSweep requires all element files
  chromosome-grouped in the same order and start-sorted within chromosome.
- **regionplot.py's `label` column is only a section key; the displayed track
  title is always `{sample_id} ({group})`** — stacking several signal types
  in one panel makes lines indistinguishable. Run one signal per invocation.
- **pyGenomeTracks' GTF track is the render bottleneck** (whole-GTF parse per
  panel: minutes vs seconds). Skip `--gtf-track` for repeat-region panels
  (telomere/centromere have no genes); if gene context is required, use the
  tabix-indexed `*.sorted.gtf.gz` and run the render in terminal background
  mode — never foreground, which times out mid-render and leaves partial
  panel dirs.
- When hand-validating motif density in a reference FASTA, uppercase the
  sequence first — assemblies are often soft-masked lowercase and a
  case-sensitive regex reports zero hits where tracts exist.
- **Answer gene/annotation questions from the local reference DB, not remote
  NCBI.** FTP/datasets endpoints for very new T2T assemblies return empty
  listings while `Database/Reference/<species>/` already has the GTF; remote
  lookup wastes turns and the user expects local paths.
- **Match the GTF to the locus contig, not to an assembly name**: accessions
  in filenames and NCBI esummary fields can disagree — grep the locus contig
  in the GTF first; zero lines means the wrong annotation.
- **Cite only the current results tree.** Output trees accumulate
  superseded analyses (e.g. a `backup/` dir holding an older annotation
  version whose cell types and effect sizes no longer exist in
  `analysis/results/`). Confirm any signal exists in the current results
  before reporting it — a dramatic finding quoted from a stale dir is worse
  than none, and annotation versions (cell-type sets) differ between them.
- **NCBI RefSeq GTFs carry the gene symbol in `gene_id` while `gene_name` is
  often empty** — parse both attributes or the nearest-gene report prints
  blanks.