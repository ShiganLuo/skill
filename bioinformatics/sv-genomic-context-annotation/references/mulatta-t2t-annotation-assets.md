# Mulatta T2T Annotation Assets (luanchao_mulatta Fiberseq project)

Coordinate system: RefSeq accessions (`NC_1334xx.1`), assembly GCF_049350105.2 T2T-MMU8v2.0.
All paths verified present.

## Reference files

| asset | path |
|---|---|
| genome FASTA + fai | `/data/16T/Database/Reference/mulatta/NCBI/Mmul_T2T/GCF_049350105.2_T2T-MMU8v2.0_genomic.fa(.fai)` |
| GTF (RefSeq RS_2025_08) | `/data/16T/Database/Reference/mulatta/NCBI/Mmul_T2T/GCF_049350105.2_T2T-MMU8v2.0_genomic.gtf` (44,631 genes, 140,820 transcripts) |
| telocen regions BED | `/data/16T/Database/Reference/mulatta/NCBI/Mmul_T2T/Mmul_T2T.telocen_regions.bed` (154 regions: telomere_core 0–15 kb / subtelomere 15–115 kb / cen_core alphaSat full domain / cen_flank 100 kb) |
| TE (rmsk lifted) | `/data/16T/Database/Reference/mulatta/NCBI/Mmul_T2T/rheMac10_rmsk_TE.lifted.bed` |
| Dfam H5 | `/data/16T/Database/Reference/famdb/dfam39_full.7.h5` |

Background fractions (computed from telocen + fai): promoter (TSS−2kb/+500) ≈ 3.52% of
genome; telomere_core 0.021%; subtelomere 0.141%; cen_core 7.69%; cen_flank 0.141%.

## Project region BEDs (Fiberseq output tree)

- `Fiberseq/fibercluster_regions/regions/regions_telomere.bed` + `regions_centromere.bed` —
  10 kb analysis windows (telomere_core / tel_junction / subtelomere / cen_core / cen_flank),
  NC_ coords. Good for fiber-level region windows, NOT full domain extents.
- `Fiberseq/telomere/regions/<sample>/<sample>.telomere.bed` — sample assembly `ptg*`
  contigs (hifiasm assembly coords). Do NOT intersect with NC_-coordinate variant tables.

## Event tables (Fiberseq/variation/germline_sv_analysis/youth_vs_aged/)

- `mei/mei_events.tsv` — 76,322 insertion events (all pbsv INS from
  `youth_vs_aged_merged.vcf` with MEI annotation via Omics `modules/sv/bin/mei_analysis.py`).
  Columns: chrom, pos, id, svlen, ins_len, supp_vec, group (youth_specific/shared/aged_specific),
  family (TE bucket), te_repeat, te_class, te_family, te_cov, te_strand, polyA, tsd,
  context (exon/intron/intergenic), gene (nearest), in_te_region, full_length_L1, rm_id.
- `mei/mei_full_length_L1.tsv` — full-length L1 subset (≥6 kb, L1 family).
- `youth_vs_aged_annotated.tab` — VEP-annotated SV table (splice consequences etc.).

## Output convention

One self-contained dir per annotation task (e.g. `mei/ins_site_annotation/`):
README.md (definitions + conclusions), `*_annotation.tsv` (per-event flags),
`*_summary.tsv` (group × class), `*_family_summary.tsv`, promoter gene/event tables,
`*_enrichment.tsv`, `*_background.txt`.
