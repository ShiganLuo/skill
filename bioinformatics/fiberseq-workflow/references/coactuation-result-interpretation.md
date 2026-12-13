# Coactuation result interpretation and coverage audit

`coactuation.py` semantics: for every pair of FIRE peaks on the same chromosome
with gap ≤ `--max-distance` (gap = region-to-region distance, not midpoint),
keep pairs where ≥ `--min-fibers` fibers cover both regions, then test co-firing
enrichment (Fisher exact + BH FDR over the kept pairs). Only PAIRS are tested —
single elements are never assessed. Parameters live in the run script next to
the output TSVs.

Output: `<sample>.coactuation.tsv` (one row per kept pair: actual_frac vs
expected_frac under independence, diff, p, q) and a summary with
pairs_tested / significant_pairs / mean_actual_minus_expected.

## Coverage audit (run BEFORE any conclusion)

1. Read the run log for `Testing N region pairs`. If N equals `--max-pairs`, the
   enumeration truncated: only a file-order prefix of the peak BED got paired.
2. Quantify what was actually covered:
   - distinct `chrom` values in the coactuation TSV vs the input fire_peaks BED;
   - per tested chrom, tested coordinate span vs the peak BED span;
   - distinct peaks appearing in `name1`/`name2` vs total peaks.
3. Estimate total eligible pairs (gap ≤ max-distance) with a sorted two-pointer
   sweep per chromosome (`bisect_right(starts, end_i + max_gap)`), and report
   tested / eligible fraction.
4. State the tested fraction in the findings. Cross-sample comparison is only
   valid inside the intersection of the two samples' tested spans — a locus
   absent from one sample's output may simply never have been tested.

Expected magnitude: total eligible pairs at 50 kb gap are ~5–8× the 200k default
cap for a whole macaque genome of FIRE peaks, so the default WILL truncate
whole-sample runs. Fix by raising `--max-pairs` above the eligible count or
chunking per chromosome (parallelizable; runtime scales linearly with tested
pairs, ~200k pairs ≈ 1 h single-core).

## Interpreting significant pairs

- Classify by gap: <1 kb = one accessible domain split by the peak caller
  (weak evidence); multi-kb = genuine same-fiber coordinated firing candidate.
- A locus where several peaks form many mutually significant pairs is a
  co-actuation hub; report observed vs expected co-fire fractions and the hub
  span.
- Check genomic context before claiming regulation: hits inside tandem repeats
  or segmental duplications (rDNA arrays, NBPF family, pseudogenes) may be
  multi-mapping artifacts — inspect MAPQ/mapping support first.
- Baseline caution: mean actual_frac is often ~0.9 (FIRE-rich regions are open
  on nearly every covering fiber), so most pairs have diff exactly 0 — absence
  of significant pairs is weak evidence, and the informative quantity is diff
  among pairs with headroom.

## Locus annotation (macaque Mmul_T2T)

Reference/annotation: `/data/16T/Database/Reference/mulatta/NCBI/Mmul_T2T/`
(`GCF_049350105.2_T2T-MMU8v2.0_genomic.gtf`). Chromosomes are RefSeq accessions
NC_1334xx.1 in karyotype order in the FASTA .fai (NC_133406.1 = first
chromosome). To annotate a locus: extract `gene` features overlapping the span
±50 kb and read `description` / `product` attributes. Small rRNA genes annotated
by `cmsearch` (source column) with Rfam xrefs are real annotations, not noise —
e.g. 5S rRNA (RF00001) genes are ~118 bp and form tandem arrays.
