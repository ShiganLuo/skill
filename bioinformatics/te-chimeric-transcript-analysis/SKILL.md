---
name: te-chimeric-transcript-analysis
description: Use when analyzing TE chimeric transcript evidence.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [bioinformatics, te, transcript-assembly, genome-stability, rna-seq]
    related_skills: [expression-pattern-interpretation, thesis-results-writing, omics-script-engineering]
---

# TE Chimeric Transcript Analysis

Produce and interpret TE-gene chimeric transcript evidence from
transcript assemblies (StringTie assembly x TE overlap): where TEs sit on
transcripts (5'/3'/internal), which families fire, and what that says
about endogenous genome-stability pressure. The locus-level TE
quantification layer (TEcount/TEtranscripts) answers HOW MUCH fired;
this layer answers what the derepressed TE DOES to host transcripts.
Both are needed for a genome-stability claim.

## When to Use

- Extending a TE derepression / locus-burst result with structural evidence.
- Comparing cell states (e.g. pluripotent vs totipotent-like) for TE-driven
  transcriptional dysregulation.
- Rerunning the analysis on a new dataset (public data, another species).
- Deciding where chimeric evidence belongs in a thesis narrative.

## Procedure

1. **Assemble, don't reuse quantification tables.** Chimeric structure
   requires genome-aligned RNA-seq -> StringTie assembly -> the Omics
   StringTie module's TEChimericTranscripts step, which emits per-sample
   `raw/<S>/<S>_TE_chimeric_transcripts.txt` (columns: transcript_id,
   locus, cov/FPKM/TPM, TE_count, TE_5p_count, TE_3p_count,
   TE_end_unknown_count, TE_internal_count, and matching `;`-separated
   `TE_*_names`). Summary/plotting via `TEChimericPlot.py` with a
   `sample_groups.tsv` (sample<TAB>group). TEcount/TEtranscripts outputs
   cannot be reinterpreted as chimeras — they carry no transcript
   structure. Every dataset compared must run the SAME chain.
2. **Get the three canonical metrics from the generator, then spot-check
   them.** `TEChimericPlot.py` now emits `<prefix>_canonical_metrics.tsv`
   (distinct-row position counts, per-1000 rates, TPM shares, TPM>=1
   robustness) and `<prefix>_family_metrics.tsv`, plus the claim-matched
   `<prefix>_structure.png` (position rates / 5' TPM share / family rates /
   robustness panels with replicate dots; `-d LABEL INPUT_DIR GROUP_TABLE`
   repeatable for combined multi-species figures, `-F fam,...` pins the
   family panel list) — regenerate through the module script and re-derive
   headline values from the per-sample tables to verify; don't hand-build
   the metrics layer (the legacy summary files remain unsafe — see
   pitfalls):
   a. Position rates per 1000 DISTINCT transcript rows: rows with each of
      TE_5p / TE_3p / TE_end_unknown / TE_internal > 0 (a row may count in
      several categories); also the distinct fraction carrying any TE.
   b. TPM shares per sample: sum TPM of category rows / total TPM.
   c. Threshold robustness: repeat (a) on TPM >= 1 rows.
3. **Validate:** claim only when (a), (b), (c) agree in direction, and
   report replicate-level TPM shares (replicates should agree tightly,
   e.g. 4.8% vs 4.9% against controls' 2.9-3.1%). When TPM shares do NOT
   agree across replicates (a bursting model may put 6.5% vs 15.6% in its
   two replicates — a few hyperexpressed chimeric loci dominate TPM),
   report both values openly and lean on the count-rate metric (which
   stays tight) for the headline; never average the spread away.
4. **Tier TE families by age/activity** before interpreting (lookup
   tables: `references/te-family-activity-tiers.md`). The
   genome-stability claim rests on young/active families (mouse:
   MT2_Mm/MERVL-int, L1MdA/Tf, IAPEz-int; human: SVA_D, HERVH-int,
   L1HS); old families (B1/B2/B3 SINEs, L2, old L1M*, MIR) staying flat
   is the built-in negative control that makes the claim specific.
5. **Report** with the interpretation grammar below and the wording rules
   in the pitfalls; integrate into the narrative per the final section.

## Interpretation grammar (position specificity carries the claim)

- 5'-end categories up + internal flat = TE acting as alternative
  promoter (transcriptional takeover at TE loci) — NOT more TE content in
  genes. 3'-end up = readthrough into TE (termination failure).
- Internal-only change = pre-existing TE content within gene bodies; no
  regulatory takeover claim.
- Substrate framing: chimeric young-L1/ERVL transcripts are the substrate
  for retrotransposition. Substrate present + DNA-level tests show no new
  insertions = pressure CONTAINED (承压而不破), a positive stability
  result — never write it as 没发现.

## Pitfalls

- **Historical pitfall (fixed 2026-11, Omics commit "fix(StringTie): TE_chimeric summary 用 distinct 行计数"): the module's `TE_chimeric_sample_summary.tsv` used to sum category columns into total_tx/chimeric_tx, so one transcript with TEs at several positions was counted in each and a derived "chimeric rate" could exceed 100%.** `total_tx`/`chimeric_tx` are now distinct-row counts (chimeric_tx = rows with any TE position; the four `*_any` columns stay non-exclusive and sum to >= chimeric_tx). Summaries generated before that fix are inflated (e.g. total_tx 75020 vs true 56342) - regenerate or recompute from the per-sample chimeric table, and always say which denominator was used.
- **Count ratios overstate effect vs TPM ratios** (bursting chimeras skew
  low-expression: e.g. 20x by count but 5x by TPM load). Headline the
  dual wording "大量新生低表达嵌合转录本 + 明确的表达负荷升高" and give
  both numbers; never lead with the raw count ratio alone.
- **A fold claim carries its control definition and its granularity.**
  State which control set the fold uses — one control batch vs pooled
  control batches moves the same ratio materially (24x vs 22x) — and
  check negative-control flatness bounds at the granularity the claim
  names: family CLASS and SUBFAMILY diverge (class 1.2x while one
  subfamily is 1.26x), so a "≤1.2 倍" bound must hold for the classes
  listed and any hotter subfamily is acknowledged in the figure/caption,
  never silently passed.
- Assembly transcript counts scale with depth/library complexity — bare
  count comparisons between groups are confounded; the per-1000 +
  TPM-share + threshold triple exists for this.
- **The module's stock summary figures plot raw counts and cannot carry
  the claims.** `TEChimericPlot.py`'s default PNGs (group_stacked /
  te_type_top / te_type_by_group) show raw transcript counts and never
  read the `TPM` column, so neither the per-1000 rates nor the TPM-share
  loads cited in prose appear in them — embedding one as the evidence
  figure contradicts the metrics the text uses. A results section citing
  these claims with no figure is a generator gap: make the generator
  produce the claim-matched figure (position rates + 5' TPM share +
  family-level rates + TPM>=1 robustness, per-sample replicate dots) per
  the module-change rule in `thesis-results-writing`, never hand-render
  one.
- Repeat multi-mapping makes locus assignment ambiguous: claim at
  TE family/subfamily level from chimeric tables, never locus level
  (locus-level claims belong to the quantification layer with its own
  statistics).
- Cross-study comparisons: only within-study contrasts (each study vs its
  own controls) — chimeric assembly is sensitive to depth, library type
  (polyA vs total RNA), and strandedness, so absolute magnitudes across
  labs are not comparable. Species mix needs per-species annotation
  (mouse GRCm39 + mouse TE names; human hg38 + human RepeatMasker) and
  separate paragraphs.
- **A group table can hold several control sets under similar names**
  (e.g. two mESC sets from different studies, each the within-study
  control for its own model). Pin every "vs its control" claim to the
  exact sample set by reproducing the cited per-1000/TPM numbers from the
  per-sample tables before building figures, and make the matched-pair
  structure explicit in figure group order and labels (e.g. mESC¹→TLSC,
  mESC²→ciTotiSC) — picking the wrong control set silently changes every
  fold change the figure shows.

## Integration into a genome-stability narrative

Chimeric evidence is the STRUCTURE/SUBSTRATE layer: place it after the
locus-level burst result (breadth) and before the section testing DNA
consequence (WES/insertions), as one bridge paragraph — not a new
subsection. It can fill either gap: system gap (public/mixed data vs the
paired in-house system the DNA section uses — anchor it in the paired
system with its derivation control) or form gap (quantity vs structure).
The downstream null then reads as 承压而不破.

When public data offer several models with different predicted
directions, write the per-model prediction matrix before running:
agreement across positive cases plus correct REVERSAL in a known-exception
model (e.g. a TE-silencing state should show chimeras drop) is the
artifact-control argument — stronger than another positive case.

General thesis-prose conventions (section plans, docx insertion, bridge
design): the user-owned `thesis-results-writing` skill; metric
interpretation of expression/set-level results: the user-owned
`expression-pattern-interpretation` skill (its stress-source dimension
consumes the locus-level TE layer that this skill complements).