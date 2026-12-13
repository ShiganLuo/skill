# SV Event × Genomic Region Annotation & Enrichment

Procedure for cross-annotating variant/insertion event tables (pbsv/SV callers)
against promoter / telomere / centromere regions and testing regional enrichment.

## Inputs

- Event table: chrom, pos, id, svlen/ins_len, group, family/te_repeat (e.g.
  `mei_events.tsv`-style output of an SV/MEI analysis module).
- Reference GTF (same assembly as the calls — check accession naming matches,
  e.g. RefSeq `NC_*.1` vs `chr*`).
- Telomere/centromere region bed (`telomere_core / subtelomere / cen_core /
  cen_flank` classes; full-length classes, not sampled windows).
- `.fai` for genome sizes (background fractions).

## Promoter definition and lookup

- TSS = transcript `start` if strand `+` else `end`; promoter = TSS−2000..TSS+500.
- Merge overlapping promoter intervals per chrom (union with gene-set kept per
  merged block); point-in-interval lookup via `bisect_right` on merged starts.
- For distance-to-TSS analyses keep a sorted per-chrom TSS list and take the
  nearest on the correct strand side: `sd = pos−tss` for `+`, `tss−pos` for `−`.

## Enrichment math

```
fold = observed / (N_events * genome_fraction_of_region)
z    = (observed - expected) / sqrt(N * f * (1-f))
```

Report fold and z per region class AND per group (youth/shared/aged-style).
Genome fractions come from the fai + region beds, printed alongside.

## Controls and sanity checks (do these before claiming enrichment)

1. **Opposite-event-type control**: run the identical region annotation on DEL
   events (dedupe VEP output by variant ID — VEP emits one row per
   consequence; classify by ID prefix like `pbsv.DEL.`/`pbsv.INS.`). If DELs
   show the same regional gradient, the effect is general SV density /
   callability, not specific to insertions.
2. **Distance-to-chromosome-end profile**: bin `min(pos, L−pos)` in kb bins,
   density = events per Mb with bin bp counted from the fai (two ends per
   chrom, clamped to `L//2`). A steep end-gradient shared by INS and DEL
   means subtelomere "insertion enrichment" is part of that gradient.
3. **Genotype-concordance check**: shared-fraction per region class and per
   event-length bin vs the genome-wide value. Hard regions (alphaSat
   cen_core) with depressed shared fraction carry calling noise — say so
   instead of interpreting counts biologically.
4. **Group symmetry**: per-group counts in the region (near-symmetric =
   polymorphism-like; one-sided needs another explanation).

## Merged quant-matrix artifact

Per-sample quant matrices (e.g. FIRE peak regions) merged by exact coordinate
match can be ~all NA for one sample (peak sets share almost no exact rows).
Always check per-column NA fraction before cross-sample use; fall back to
per-sample region files with a nearest-peak window join, and note that
peak-defined regions saturate presence-style metrics (percent_accessible=1.0).

## Sample mapping

Never assume merged-VCF column order maps to group labels. Verify:

```bash
for s in SAMPLE1 SAMPLE2; do zgrep -m1 '^#CHROM' $s/$s.sv.vcf.gz | cut -f10-; done
```

## Enrichr API (gene-list GO/KEGG) quirks

- `addList` requires multipart/form-data: `curl -F 'list=@genes.txt'
  -F 'description=x' https://maayanlab.cloud/Enrichr/addList`. A plain
  urlencoded POST (urllib) returns HTTP 400.
- `enrich?userListId=...&backgroundType=LIB` response rows are
  `[rank, term, p, combined_score, odds_ratio, genes, adjusted_p, old_p,
  old_adj]` — NOT the documented order. Naive `term[3]`-as-adj_p mapping
  produces values > 1 (that's the combined score). Validate `adjusted_p ≤ 1`
  before writing the output table.
- Non-model species (macaque): gene symbols ≈ human for exploratory mapping;
  label results as human-ortholog exploratory. Exclude `LOC*` symbols.
- Output one TSV with library, term, pvalue, adj_p, odds_ratio, genes.
