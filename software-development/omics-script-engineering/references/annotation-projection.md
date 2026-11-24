# Annotation projection: a GTF for an assembly with no official annotation

Depth companion to `snakemake-module-wiring.md` ("Filling a genome entry").
Implementation home: `modules/gtfbuild/` (LiftOff + gffread + QC, one SIF
env, standalone-runnable).

## Decide first

1. Confirm the annotation really is absent: NCBI FTP dir listing of the
   assembly (a GFF/GTF would be there), `*_feature_count.txt` (0 gene
   features = unannotated GCA), and Europe PMC for a paper supplement.
   RefSeq (GCF) may annotate later — a projected GTF is replaceable.
2. Choose the route:
   | route | when |
   |---|---|
   | project same-strain/same-species annotation (default) | reference and target are close (e.g. two C57BL/6 assemblies); this is standard practice — Ensembl Rapid Release and IGI project annotations onto new assemblies rather than waiting |
   | run the core pipeline now, disable annotation-dependent modules | the projection is contested or the user wants official-only results |
   | ab initio + transcript evidence (BRAKER3, or StringTie+PASA) | the species' own RNA-seq exists; near-official quality, much more compute |
3. Projection caveat to state: gene structures come from the SOURCE
   annotation's transcript set — UTRs and isoforms reflect the source, not
   the target's actual expression.

## LiftOff recipe (what gtfbuild_liftoff runs)

```bash
liftoff -g source.gtf -o lifted.gff3 -u unmapped.gff3 -p <threads> \
    -a 0.5 -dir <outdir>/<name>.liftoff_intermediate target.fa source.fa
gffread lifted.gff3 -T -o lifted.gtf
python modules/gtfbuild/bin/gtfbuild_add_gene_features.py \
    --gtf lifted.gtf --out lifted.gtf.tmp && mv lifted.gtf.tmp lifted.gtf
```

- Source annotation: GENCODE basic set suffices for gene-context work
  (promoter/exon/intron/intergenic, TSS anchors); comprehensive only adds
  alternative isoforms.
- Flag names drift across liftoff versions: unmapped output is `-u`, the
  coverage threshold is `-a` (`-unmapped`/`-coverage` are errors). Read
  `liftoff -h` before wiring.
- `-dir` keeps multi-GB intermediate FASTA/SAM out of the CWD; safe to
  delete after QC. `-copies` (extra paralog search) is off by default —
  irrelevant for gene-context annotation, costs runtime. Separately, LiftOff
  caches a minimap2 index `<target>.mmi` BESIDE the input FASTA (multi-GB,
  ignores `-dir`) — a reusable reference index for later liftoff/WGA runs on
  that assembly (same standing as the bowtie2/bwa index dirs in the reference
  tree); keep or delete it deliberately.
- Write generated wrappers with one command per line under `set -e` (see
  SKILL.md pitfalls — `&&` chains swallow failures).

## The gene-feature gap (must handle)

`gffread -T` emits transcript/exon/CDS lines but NO `gene` lines. Peak
annotators and TSS-anchor tools filter on `feature == "gene"` and would
silently treat every peak as intergenic. Always post-process with
`gtfbuild_add_gene_features.py` (derives one gene line per gene_id from
transcript spans, keeps gene_id/gene_name attributes).

## QC and acceptance

`gtfbuild_qc` reports source vs lifted gene/transcript/exon counts,
unmapped features, partial transcripts, extra copies. Same-strain
projection should reach ~99% gene mapping with 0 partial models; anything
below ~95% means wrong source annotation or coordinate mismatch — stop and
check before registering. Then smoke-test the GTF with the real consumer
inside its container (e.g. the peak annotator on a synthetic peak that
should be a promoter) — feature counts alone do not prove consumability.
A re-run may swap an equivalent paralog at duplicated loci (e.g. retro-gene
pairs sharing one locus): LiftOff's tie-break order is nondeterministic.
Judge reruns by gene LOCUS and counts, not raw line diffs — identical
metrics plus a handful of swapped paralog names is a pass. To prove the
whole recipe reproducible, rerun the module in a fresh output dir and
`cmp` the products against the delivered ones (interval BEDs should match
byte-for-byte).

## Register with provenance

Name the file to encode its origin
(e.g. `GCA_<acc>_<name>_<src>_liftoff.gtf`) so nobody mistakes it for an
official annotation; register it in `config/<W>.json` under
`genome.references.<name>.gtf` and keep the QC TSV beside it. Install the
FULL product set (gtf + QC + lifted BED) into the reference tree in one
pass right after QC: the workdir is disposable (users clean
`output/<module>/` wholesale), and a half-installed reference tree surfaces
as unrelated per-rule failures long after the task (annotation consumers
need the BED, TSS anchors need the GTF — each rule dies on its own missing
file). When an
official GTF appears, swap the path and re-run only the annotation rules.
Both final products open with `#` comment headers (consumers skip them):
the GTF carries `#!genome-build` / `#!annotation-source` /
`#!annotation-method` / `#!note` (projected, not official), the BED a
`#target-genome` / `#lifted-from` block plus a `#`-prefixed column-name
line. Write headers WITHOUT timestamps so the products stay byte-comparable
across reruns.

## Interval BED projection (repeats, censat regions)

Interval files (RepeatMasker TE BED and similar) must NOT go through LiftOff
or any per-sequence mapping: TE copies are near-identical, so sequence
mapping lands on paralogous loci instead of orthologous ones. Project
coordinates through whole-genome-alignment synteny (`gtfbuild_wga` +
`gtfbuild_liftover_bed`):

```bash
minimap2 -cx asm5 -t <threads> --secondary=no target.fa source.fa > wga.paf
paftools.js liftover -q 5 -l 50000 wga.paf source.bed > lifted.bed
```

- Direction: intervals lift from the minimap2 QUERY (second positional) to
  the TARGET (first positional) coordinates. Check the output's column 1 —
  target sequence names mean the order is right; swapped args silently emit
  source-named output.
- Precondition: the source BED's column-1 names must equal the SOURCE
  FASTA's contig names — paftools joins on names, and a UCSC-style `chr1`
  BED against an Ensembl bare-`1` FASTA lifts ZERO intervals with a success
  exit and lift_rate 0.0 (the restore step then writes an empty/header-only
  product). Normalize names into a work copy (strip `chr`, skip any bare
  header row) and point the rule's source_bed at it, keeping the delivered
  source untouched. lift_rate ≈ 0 over millions of in_intervals is this
  mismatch until proven otherwise — diff `cut -f1 <bed> | sort -u` against
  the source FASTA's contig names before re-running anything.
- `-l 50000` is the mechanism: only intervals inside long collinear blocks
  are carried, and those flanks are what place a TE at its orthologous
  locus; intervals in structurally divergent regions drop out — report
  out/in lift_rate as the projection QC.
- paftools.js liftover REPLACES the source annotation columns: it emits new
  coordinates + an old-locus `chrom_start_end` name + score + strand and
  drops everything else. Join each lifted row back to its source row(s)
  through that name field to restore the annotation columns
  (`gtfbuild_restore_bed.py` does this; coordinate keys are unique apart
  from a handful of duplicate loci — emit every match).
- Column contract follows the CONSUMER, not the source dump: repo BED
  consumers parse col4 as the name (repeat type), while source files may
  carry strand there and the TE name in col5. During the restore-join emit
  the consumer's layout (e.g. `chrom start end <name> . strand family
  class`), keeping the source's extra fields as trailing columns.
- Expect WGA of two same-strain mammalian assemblies to take ~1h at 48
  threads; the PAF is reusable for every later interval projection between
  the same assembly pair, so keep it beside the outputs.
