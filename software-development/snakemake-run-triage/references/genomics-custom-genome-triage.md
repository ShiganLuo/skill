# Custom-genome (T2T / liftoff / non-model) triage for variant pipelines

Depth for the SKILL.md pitfalls that fire when a pipeline built around
Ensembl/UCSC reference genomes is pointed at a custom assembly. Examples:
T2T assemblies with RefSeq-style contig names (CM166248.1), liftoff GTF
annotations, mESC/patient-derived custom builds.

## VEP: custom genomes have no cache — use --gtf, never --offline

`vep_install -s <custom_genome>` always dies with `No matching species
found` (exit 255): Ensembl hosts caches only for reference assemblies. The
annotation route is VEP's custom mode:

1. Prepare the GTF exactly: `grep -v '^#' in.gtf | LC_ALL=C sort -t $'\t'
   -k1,1 -k4,4n -k5,5n | bgzip > sorted.gtf.gz && tabix -p gff
   sorted.gtf.gz`. `-t $'\t'` is NOT optional: GNU sort's default field
   separator is any blank, so a source column containing spaces (NCBI
   writes "Curated Genomic") silently shifts the numeric keys onto the
   wrong fields — the sort "succeeds" and tabix dies later with
   `Unsorted positions on sequence #N`. Liftoff/RefSeq GTFs are NOT
   start-sorted as shipped; unsorted input fails or silently loses
   overlaps. Verify orderedness with a small parser that skips `#` lines
   and asserts monotonic starts per chromosome — `sort -c` false-positives
   on the header lines themselves.
2. Run `vep --gtf sorted.gtf.gz --fasta genome.fa ...` WITHOUT `--offline`
   or `--cache`: `--offline` implies `--cache`, and the two modes conflict —
   VEP then demands a `<dir_cache>/homo_sapiens` directory and dies before
   reading any data. VEP sets offline mode by itself under `--gtf`+
  `--fasta`.
3. Sanity-check output: sample variants genome-wide (e.g. every Nth record)
  — the head of a chromosome is intergenic and a head-only probe shows zero
  gene hits even when annotation works.
4. The INPUT VCF must be fully sorted, not just the GTF: SURVIVOR `merge`
  emits chromosome-grouped but position-unsorted VCF, and VEP custom mode
  aborts on it with `The input file appears to be unsorted`. Sort at the
  producer (`bcftools sort -T <tmp> -O v -o <out>` over the SURVIVOR
  output) so every downstream consumer inherits the contract; downstream
  `bcftools view -i` filtering preserves that order. TRA records in a
  pbsv-derived callset are dropped with `TRA is not a supported structural
  variant type` warnings — expected attrition, not a bug.

Wrong-species cache is worse than no cache: a cache for another organism
runs to completion and skips 100% of variants with `Chromosome <contig> not
found in annotation sources` — an empty annotated table with a success
exit code. Check the species/assembly keys in the run config against the
actual reference whenever a config was copied from another project.

SYMBOL content: with a liftoff GTF whose `gene_name` attributes are real
symbols, VEP's tab output SYMBOL column is populated directly; when
`gene_name` is only an ENSxxx ID, downstream symbol-based steps (Enrichr,
oncoprints) get nothing — plan an ID-to-symbol map (a geneIDAnnotation CSV
from the matching GENCODE release) rather than debugging the enrichment.

## RepeatMasker: container Dfam ships only partition 0

`RepeatMasker -species 'mus musculus'` inside a containerized install
typically fails with `Taxon ... is in partition N ... this partition is
absent`: conda/mamba RepeatMasker bundles only `dfam39_full.0.h5`. Fix
without rebuilding the container:

1. Fetch the missing partition once:
   `aria2c -x 16 -s 16 -o dfam39_full.<N>.h5.gz
   https://www.dfam.org/releases/Dfam_3.9/families/FamDB/dfam39_full.<N>.h5.gz`
   (correct path segment is `/families/FamDB/`; partitions are ~9 GB
gzipped, ~60 GB decompressed for rodent).
2. Extract a species-specific library with the container's own famdb.py —
   note this CLI has no `curate` subcommand; the working invocation is:
   `python <RepeatMasker>/famdb.py -i dfam39_full.<N>.h5 families -a -d
   -f fasta_name --include-class-in-name --add-reverse-complement
   'mus musculus'` → a few-hundred-family FASTA.
3. Pass it as `RepeatMasker -lib species_te_lib.fa` (NOT `-species`) —
   `-lib` bypasses the FamDB partition lookup entirely, so the container
   stays stock and the library is a small reusable file.

When a partition-complete FamDB copy is already on disk (e.g. a shared
`Database/Reference/famdb/dfam39_full.7.h5`), skip the partition fetch
and curate with the repo's h5py-based extractor instead of the
container's famdb.py: `python3 modules/sv/bin/utils/famdb.py -i
dfam39_full.7.h5 -s rhesus -o rhesus_te_lib.fa` — aliases cover rhesus /
macaque / mulatta (taxid 9544), and any python with h5py works (often
the system python; the smk env lacks h5py). Keep every
`<species>_te_lib.fa` beside the h5 so all genome reference blocks point
at one stable home.

## Contig-name assumptions in prep/plotting code

Scripts written against UCSC genomes assume `chr1..chrY,chrM` and
`chr`-prefixed names in three places, all silent-failure modes on a CM*/
NC*-accession assembly:

- Hardcoded chromosome filters (`if chrom not in chr_list: continue`)
  silently drop every record → empty plots/tables with success exits. Fix:
  derive the chromosome set from the reference FASTA/.fai; keep the chr*
  filter only when the FASTA actually uses chr names.
- `chr`-prefix normalizers (`paste0("chr", x)` without a guard) corrupt
  accession names (CM166248.1 → chrCM166248.1) so every record misses its
  sector. Guard: only prefix plain numeric/X/Y/M names.
- Ideogram loaders that take a UCSC species id (`initializeWithIdeogram(
  species=...)`) fetch the WRONG species' cytobands for a custom genome —
  and a stale config may name a different organism entirely. Prefer a
  karyotype derived from the actual FASTA (chrom + length) over any
  species lookup; keep species lookup as the fallback for standard builds.
- R plotting scripts in containers: verify library availability before
  relying on tidyverse verbs — containers often ship circlize/ComplexHeatmap
  without dplyr. Write binning/aggregation in base R.

## End-to-end replay rule

A custom-genome rerun touches several independent stages (annotation
source, repeat library, plot chromosome universe). Probe each stage with a
small real subset, then replay the FULL rule script (its generated wrapper,
  or the script's own CLI) with a sandbox output prefix before handing the
  rerun back — the next stage frequently hides a second name/flag bug that
  per-stage probes never reach.