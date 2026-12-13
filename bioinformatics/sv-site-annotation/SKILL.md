---
name: sv-site-annotation
description: "Use when annotating insertion sites vs genomic features."
version: 1.0.0
author: Nous Research
license: MIT
tags: [bioinformatics, sv, mei, enrichment, genomics, vep]
metadata:
  hermes:
    tags: [bioinformatics, sv, mei, enrichment, genomics]
    category: bioinformatics
    related_skills: [fiberseq-workflow, scientific-figures]
triggers:
  - user asks where variant/insertion sites fall relative to promoter, telomere, centromere, or repeat features
  - user asks whether a site set is enriched in a genomic feature class
  - user says 继续挖掘 about insertion/SV site context or annotation
---

# SV Site Annotation & Enrichment

Annotate a site table (SV breakpoints, MEI insertions, peaks) against
feature classes and quantify enrichment vs genome background — with the
controls that separate real signal from callability artifacts.

## When to Use

- Overlap/enrichment questions over an SV, MEI, or peak site table
  ("在 promoter 上有吗", "在端粒/着丝粒上有吗", "是否富集").
- Deep-dive follow-ups on such a table (distance profiles, TSS distance,
  per-family breakdown, GO of hit genes).
- NOT for de novo SV calling, VEP annotation itself (Omics `modules/sv`),
  or repeat-family classification (mei_analysis.py) — those produce the
  input tables this skill consumes.

## Procedure

1. **Resolve inputs.** Site table with chrom/pos (+ group, family, length);
   reference GTF + `.fai`; feature beds (telocen, repeats). Match coordinate
   namespaces first (RefSeq `NC_` accessions vs `chr` vs assembly `ptg`
   scaffolds) — telomere beds from read-level pipelines may use assembly
   contigs and cannot be intersected with reference-coordinate calls.
2. **Resolve sample↔group mapping before any per-group claim.** VCF sample
   columns carry BioSample IDs, not study labels; read them from the merged
   VCF header and resolve each to the real sample via
   `zgrep -m1 '^#CHROM' <per-sample>.vcf.gz`. Group labels derive from VCF
   column order (control first) — verify which column is which before
   labeling results youth/aged, ctrl/exp.
3. **Feature annotation.** Promoter = transcript TSS −2 kb/+500 bp from the
   GTF (`transcript` rows; TSS = start on `+`, end on `−`), merged per chrom,
   looked up per event with bisect. Prefer curated full-region feature beds
   (e.g. a `*.telocen_regions.bed` with telomere_core/subtelomere/cen_core/
   cen_flank spans) over window-sampling beds made for coverage displays.
4. **Enrichment vs background.** For each class: fold = observed /
   (N × class genome fraction from `.fai`/bed bp); report observed, expected,
   fold, and a z-score. Genome-fraction denominators include regions where
   the caller is blind — a fold near 1.0 can hide noise, and a fold > 1 can
   be a callability gradient. Never report a fold without step 5's controls.
5. **Controls (the actual analysis).** Run all three before interpreting:
   - *opposite event type* (DEL vs INS, or all-site vs peak-site): plot
     density vs distance-to-chromosome-end for both; a gradient shared by
     both types is structural instability/callability, not type-specific;
   - *shared fraction per class* (two-sample genotyping concordance):
     depressed shared% vs genome-wide marks a noisy class whose counts
     should not be interpreted;
   - *shared fraction by event length × class*: noise concentrates in
     short-medium events inside hard regions.
6. **Follow-ups** the user expects when they say 继续挖掘: TSS-distance
   binning × repeat family (density per bp, bins differ in width); gene-list
   GO/KEGG; per-chromosome consistency of any enrichment (one chromosome
   driving it = artifact suspicion).
7. **Figures + TSVs.** One message per figure, house spec via the
   `scientific-figures` skill; every PNG gets its data TSV in the same dir;
   write a README.md in the output dir with definitions, conclusions, and
   honest caveats (they travel with the data, not just in chat).

## Pitfalls

- **Enrichr `addList` needs multipart**: `curl -F list=@genes.txt -F
  description=x`; a urlencoded POST returns HTTP 400 with no hint. Keep the
  returned `userListId` for the `/enrich` call.
- **Enrichr `/enrich` row layout**: `[rank, term, pvalue, combined_score,
  odds_ratio, genes, adjusted_p, ...]` — adjusted p is index 6, not 3.
  Reading index 3 as adj_p yields values > 1 and false 'significant' claims.
- **VEP `*_annotated.tab` is one row per variant-consequence**: the same
  variant appears once per affected transcript. Dedupe by
  `#Uploaded_variation` (id prefix `pbsv.INS.`/`pbsv.DEL.` doubles as the
  event-type filter) before counting events.
- **Zero calls in telomere_core is mappability, not biology**: telomeric
  repeats cannot be aligned/called; always phrase the zero with the method
  caveat instead of a biological conclusion.
- **GO on non-model-species symbols is exploratory**: submitting macaque
  gene symbols to human-centric libraries is an ortholog approximation —
  label it as such; 'no FDR-significant term' is a reportable result, not a
  failed run. Do not pad the report with nominal-p themes without the adj_p
  next to them.
- **Cross-sample signal matrices need a unified region set**: merged
  per-sample quant matrices often join on exact coordinates and collapse to
  near-empty; before designing a per-site comparison, check NA rates per
  column and the value distribution for definition-driven saturation.
- **Distance-profile bins need bp-normalized denominators**: raw counts per
  distance bin lie (end bins are tiny); report events/Mb with bin bp from
  the `.fai`, and note that interior denominators include uncalled sequence.