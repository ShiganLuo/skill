# MEI/SV event triage and read-level verification

## mei_events.tsv semantics

Written by the germline SV/MEI analysis (`variation/germline_sv_analysis/<contrast>/mei/`).
One row per called insertion; key columns:

- `group`: `aged_specific` / `youth_specific` / `shared` — derived from
  `supp_vec` (per-sample support bitstring in the CALLSET's sample order;
  trust `group`, not a guessed bit order).
- `context` + `gene`: `intergenic` / `intron` / `exon`; `gene` carries the
  RefSeq `gene_id` (which IS the symbol in these GTFs — `gene_name` is
  often empty).
- `family` / `te_repeat` / `te_class` / `te_family`: TE classification
  (Alu, L1, LTR, ERVK, ERVL-MaLR, SVA, simple_repeat, ...).
- `ins_len`, `full_length_L1`, `polyA`, `tsd`: impact signals — full-length
  L1 (True), young subfamilies (AluY/AluYf1/L1HS), polyA tail, target-site
  duplication all indicate a real retrotransposition event.

## "Too many insertions": polymorphism-vs-de-novo sanity checks

When the MEI catalog size itself is questioned ("too many insertions for a
genome that should be conserved"), prove the events are standing
polymorphism plus reference divergence before discussing mutation burdens:

1. **Count the individuals behind the groups.** supp_vec width = number of
callset samples; a 2-bit supp_vec (values 10/01/11) means ONE individual per
group, so tens of thousands of `*_specific` events are inter-individual
polymorphism by construction — germline de novo MEI rates are ~1/40-1/100
births (Feusier et al. Genome Res 2019, doi:10.1101/gr.247965.118), four
orders of magnitude below such counts. A single-haplotype reference absorbs
one individual's alleles as "insertions", inflating both specific arms.
2. **Check group symmetry per family.** Polymorphism yields near-identical
   youth_specific vs aged_specific counts for every family (log2FC within
   ~±0.05); real age accumulation is one-sided. Symmetry also downgrades
   the diff table's p-values to large-n artifacts — never report them as
   group effects.
3. **Quantify exon depletion as the conservation signal.** Merge exon
   intervals from the local GTF, divide the exomic genome fraction by the
   observed exon-context fraction of events (e.g. 3.7% exome vs 0.06% of
   MEIs ≈ 57x depletion). That depletion IS purifying selection working
   (cf. gnomAD-SV selection against coding SVs, Collins et al. Nature 2020,
   PMID 32461652): conservation constrains insertion SITES, not
   inter-individual COUNTS.
4. **Fingerprint family quality before quoting totals.** Bona fide
   retrotransposition: median te_cov ≈0.96, polyA ≈40% (Alu), TSD present.
   `unclassified`/`short_unclassified`/`other` buckets with polyA ≈0.1%,
   median ins_len <350 bp, and >1/3 of rows lacking te_repeat are mostly
   small random insertions / assembly noise — filter or report separately
   from family totals (they can be ~40% of rows).
5. **Macaque SVA rows are real, not annotation errors.** Rhesus carries
   SVA2/MacSVA insertions (te_repeat=SVA2, in_te_region=MacSVA), few in
   number, plus FOUR currently active Alu lineages — Old World monkey
   retrotransposition is more active than human (Han et al. Science 2007,
   doi:10.1126/science.1139462), so an Alu-heavy catalog is expected.

Anchors for report wording: individual SV/MEI burden — Sudmant et al.
Nature 2015, PMID 26432246; polymorphic active elements — Brouha et al.
PNAS 2003, doi:10.1073/pnas.0831042100.

## Triage procedure for "which genes related to X are hit"

1. Filter to genic events (`gene` non-empty); report context counts first
   (almost everything is intronic — that is the Alu background expectation,
   not a finding).
2. Intersect gene symbols with a curated pathway set (genome stability:
   references/genome-stability-genes.md; build analogous lists for other
   themes). Rank candidates by impact signals: exon/splice consequence >
   full-length L1 / multi-kb LTR in intron > young-TE intron hit > old-Alu
   intron hit.
3. Separate presence/absence (`group`) from effect: with n=1 per group,
   `*_specific` means polymorphic between two individuals, NOT a group or
   aging trend. Say so in the report.

## Read-level verification (always before claiming presence/absence)

Figures and coverage tracks cannot establish that an insertion is present;
prove it from CIGARs with pysam inside the fiberseq SIF
(`apptainer exec /data/16T/Database/env/fiberseq/fiberseq.sif python -`):

```python
# per sample: fetch around the breakpoint, walk CIGAR tracking ref pos,
# sum I ops near the breakpoint; skip unmapped/secondary/supplementary
for r in af.fetch(chrom, pos - pad, pos + pad):
    if r.is_unmapped or r.is_secondary or r.is_supplementary: continue
    ref = r.reference_start; ins = 0
    for op, ln in r.cigartuples or []:
        if op in (0, 2, 7, 8): ref += ln          # M/D/=/X advance ref
        elif op == 1 and abs(ref - pos) <= pad: ins += ln   # I
    if ins >= threshold: sizes.append(ins)
```

- Set `threshold` to ~half the EXPECTED insertion size (a 299 bp Alu is
  invisible to a >=500 bp threshold — zero hits then means wrong
  threshold, not absence).
- Sizes clustering at the called `ins_len` in one sample and absent in the
  other confirms `group`; comparable carrying-read counts in both confirms
  `shared`. Carrying vs spanning reads hints zygosity (half the spanning
  reads carry it => likely heterozygous).
- Spanning-read COUNTS are similar whether or not an insertion exists
  (inserted bases align as CIGAR I, and a non-carrier spans cleanly) — only
  the insertion-size profile distinguishes carriers.

## Deletions and other SVs (NOT in mei_events.tsv)

mei_events.tsv carries insertions only. For deletions/duplications use the
contrast's merged callset `variation/germline_sv_analysis/<contrast>/
<youth_vs_aged_merged.vcf>` (INFO `SUPP_VEC` + `SVLEN` + `SVTYPE`; SUPP_VEC
is a bitstring in callset sample order — map bits to samples via one event
whose group is already known, never assume the order) and the VEP table
`<contrast>_annotated.tab` (data columns: Consequence idx 6, IMPACT idx 13,
SYMBOL idx 18; most rows are intron_variant/MODIFIER, so filter to
coding/splice consequences first, then fall back to event size within
curated genes).

Verify a deletion like an insertion but on D ops: walk the CIGAR, accept
op==2 near the breakpoint with length within ~15% of |SVLEN|; carriers in
one sample and zero in the other confirms specificity. The SAME check
distinguishes a real homozygous deletion (all spanning reads carry D) from
a heterozygous one (about half), which the figure cannot tell you.

## Tandem-repeat arrays: shifted breakpoints and alignment holes

Calls inside tandem-repeat / simple-repeat motif blocks are array-length
polymorphisms, and both verification and figure reading mislead there:

- **"0 supporting reads" from a breakpoint-local check is not absence.** A
  same-size indel at a SHIFTED breakpoint (hundreds of bp away, tens of bp
  in length) falls outside position tolerance and reads as "no support".
  Before claiming sample specificity, dump EVERY I/D op >= 50 bp in the
  window for both samples and compare size AND position profiles: a
  comparable-size call at a shifted position in the other sample is a
  polymorphic array, not a private event.
- **A coverage hole is an alignment artifact until proven otherwise.** In
  divergent arrays the molecules often physically span the locus (read
  reference_start->reference_end span coverage has no holes) while minimap2
  soft-clips them (multi-kb terminal clips) or split-aligns them (SA tags)
  and scatters per-molecule shifted D ops, so aligned-block coverage shows
  holes and fiberbrowser draws fiber breaks. Compare M-block coverage
  against span coverage to separate "no molecules" from "no alignment",
  and report the latter as an alignment gap — never as a deletion or as
  absence of the sequence.
- A patchwork of different D ops at different offsets within one sample
  (several lengths, each on a few molecules) is the signature of array
  copy-number variation — reframe the locus as length polymorphism between
  individuals and drop "sample-specific deletion" wording.

## Telomere-proximal gap scan (SVs the main callset misses)

Germline callers (pbsv/SURVIVOR) rarely call SVs in subtelomeric repeats;
a fiberbrowser coverage-gap annotation ("deletion X.X kb") is often the
only sign. Scan systematically: per chromosome, first/last 500 kb windows,
per-base aligned-block coverage, interior zero-coverage runs >= 10 kb per
sample. Gaps at the same locus in BOTH samples are low-mappability
artifacts; sample-specific gaps are candidate SVs (verify each with the
D-op CIGAR check above). Always report both counts — the shared/artifact
share is large — and prefer this scan over trusting the SV VCF in the 500
kb end windows. Telocentric karyotypes (macaque) put pericentromeric
sequence in the p-arm windows, so expect most runs there.

## Somatic mosaicism screen (carrier molecule fraction)

Private events between two unrelated individuals are mostly germline
polymorphism; the aging-relevant single-molecule signal is somatic
mosaicism. Classify every candidate event BEFORE follow-up by **carrier
molecule fraction = carrying molecules / spanning molecules within one
bulk sample** — NOT a population allele frequency (undefined at n=2
individuals). Expected values: germline het ≈0.5, hom ≈1.0, heterozygous
somatic clone present in fraction f of cells ≈ f/2; with 25-40 spanners the
SE at 0.5 is ≈0.08-0.10, so 0.40-0.60 is indistinguishable from het.

Per sample, count carriers among spanning reads (primary only,
ref_start <= pos-pad and ref_end >= pos+pad, require >=5 spanners).
**Soft-clip-aware counting is mandatory for insertions >=1 kb**: the
aligner often TERMINATES carrier alignments at the breakpoint and
soft-clips the inserted sequence (terminal clip length ≈ insertion
length), so CIGAR-I-only counting drops those carriers from numerator AND
denominator and mimics mosaicism (true het events measure ≈0.25-0.35).
Also count reads terminating within ±500 bp of the breakpoint with
terminal soft/hard clip >=800 bp (clip length ≈ insertion length) as
carriers AND spanners. Before trusting any mosaic call, spot-check 3-5
loci by printing every read's ops and confirm the corrected fraction lands
at ≈0.5 for het-looking events; a "mosaic" distribution with the same
median in both samples/groups is a systematic counting artifact, not
biology.

Bins (on the corrected fraction): ref <0.05, mosaic_lo 0.05-0.35, het
0.35-0.65, mosaic_hi 0.65-0.95, hom >=0.95. `*_specific` events at AF≈0.5/1.0 in their carrier sample are
private germline polymorphisms — report them as such and stop; an excess of
mosaic-bin events in one group is candidate somatic accumulation
(retrotransposition / clonal mosaicism) and is the interesting follow-up.
Report the AF-class distribution per called group, not just carrier counts.
Scanning ~1-2k events x 2 samples with a ±600 bp fetch takes minutes; batch
it as one pysam script inside the fiberseq SIF.

## Expression-level follow-up with matched transcriptomics

When a scRNA-seq/bulk RNA cohort is offered to validate candidate events:

- **Confirm cross-assay sample identity before anything else.** A
  "matched" transcriptomic cohort may carry a DIFFERENT individual for the
  same group label (same "aged" group, another animal). Individual-level
  claims (private SV -> expression effect) require the same individual;
  a group-level match only supports group-level statements. List sample
  IDs per assay side by side and say which claims the pairing supports.
- **Unnormalized pseudobulk count matrices scale with cell number and
  depth, not biology.** Before interpreting any global up/down shift,
  compare housekeeping genes (GAPDH/ACTB/RPL13A/...) and the genome-wide
  median sample ratio — if they carry the same shift it is technical.
  Trust size-factor-normalized DESeq2/edgeR output instead, and check the
  pipeline's `significant` flag (it may enforce an effect-size cutoff that
  padj alone does not show) before quoting significance.
- 10X outs often keep only `possorted_genome_bam.bam.bai` after storage
  cleanup — splicing/allele-level validation of exon or splice-tract
  events is then impossible without re-alignment; fall back to bulk or
  long-read RNA for those questions.
- Expected negative-result shape: intronic/regulatory SVs usually show no
  gene-level expression change; report "no transcriptional consequence
  detected at gene level" instead of forcing a story from raw counts.
