---
name: sv-genomic-context-annotation
description: "Use when annotating SV/insertion sites with genomic context."
version: 1.0.0
author: Hermes Agent
license: MIT
tags: [bioinformatics, sv, mei, annotation, enrichment]
metadata:
  hermes:
    tags: [bioinformatics, sv, mei, annotation, enrichment]
    related_skills: [fiberseq-workflow, bioinformatics-sv-frequency-correction]
triggers:
  - user asks whether SV / MEI / insertion sites fall on promoters, telomeres, centromeres, or repeats
  - user asks whether variant sites are enriched in a genomic feature class
  - user says 继续挖掘 on an SV/MEI event table (region / context annotation)
---

# SV Genomic Context Annotation

Annotate a variant/insertion event table (SV, MEI, transposon insertions) with genomic
feature classes (promoter, telomere, centromere, TE) and quantify enrichment against
genomic background.

## When to Use

- "在 promoter 上有吗 / 在 telomere, centromere 上有吗"-style questions over an SV/MEI event table
- Enrichment of variant sites in any genomic feature class (promoter, repeat, compartment)
- Building the region-annotation layer on top of a pbsv/Sniffles/MEI call set

Not for: producing the event table itself (the SV/MEI calling pipeline owns that), or
read-level validation of individual events (fiberseq-workflow + browser tracks).

## Procedure

1. **Orient on the event table and its coordinate system.** Read the header, count rows,
   note chrom naming (RefSeq `NC_` accessions vs assembly `ptg*` contigs). Check every
   region BED's chroms against the event table before intersecting.
2. **Build region sets** (one BED/definition per feature class; state the exact window in
   every result):
   - Promoter: parse GTF `transcript` rows; TSS = start on `+` strand, end on `−` strand;
     window TSS−2 kb .. TSS+500 bp (transcript-level TSS captures alternative promoters).
     Merge overlapping windows, keep the gene-name set per merged block.
   - Telomere/centromere: the reference-coordinate telocen BED (telomere_core 0–15 kb,
     subtelomere 15–115 kb, cen_core alphaSat domain, cen_flank 100 kb).
   - TE/repeat: the lifted rmsk BED for the species.
3. **Annotate in one Python pass**: sort merged interval starts, `bisect_right` per event
   (76k events is instant in pure Python — no bedtools needed). Write a per-event TSV with
   region class, in-promoter flag, and promoter gene set.
4. **Summarize**: group × class counts, family × class counts, promoter-hit gene table with
   per-group counts and any binary event flags (e.g. full-length L1), plus a promoter-hit
   event detail table.
5. **Enrichment**: observed event % in each class vs the class's % of genome bp (interval
   sums over the .fai total). Report fold + binomial z. Only call enrichment when fold is
   large AND the class's shared/concordant fraction is intact (see pitfalls).
6. **Deliver** as a self-contained output dir: README.md with definitions + conclusions,
   summary TSVs, per-event annotation TSV, enrichment TSV, background calculation.

## Pitfalls

- **Repeat-region SV counts measure mapper/caller blindness, not biology.** Zero hits in
telomeric repeat tracts and a collapsed shared (concordant) fraction in alphaSat (e.g. 8.9%
vs 28.6% genome-wide) are technical signatures of unmappable sequence and noisy genotyping.
Always tabulate the shared/concordant fraction per region class before interpreting counts.
- **Enrichment background must be the same definition's genomic bp fraction.** Region classes
differ hugely in size (alphaSat core ~7.7% of the mulatta genome, telomere tract 0.02%);
raw counts across classes are meaningless without the bp-fraction denominator.
- **Sample-level region BEDs may live on a different coordinate system** (assembly `ptg*`
contigs) than the variant table (reference `NC_*` accessions). Intersecting across systems
gives silent zero hits. Use the reference-coordinate region BED, or liftover first.
- **Large-insertion read-level validation is soft-clip diluted.** Reads carrying 6–7 kb
insertions are soft-clipped at the insertion point by minimap2, so carriers drop out of both
numerator and denominator of a spanning-read ratio. Count carrier molecules per haplotype
in the flanking window instead.
- **Promoter gene attribution has two truths**: the pipeline's nearest-gene column is the
display label; overlap truth is the merged-interval gene set (overlapping genes share one
merged block). Keep both columns; report the pipeline label, verify with the gene set.

## Support files

- `references/mulatta-t2t-annotation-assets.md` — reference paths, region definitions, and
event-table schema for the luanchao_mulatta Fiberseq project.
- `scripts/annotate_variant_sites.py` — parameterized event×region annotator producing the
standard output set (per-event TSV, summaries, promoter genes/events, enrichment, background).