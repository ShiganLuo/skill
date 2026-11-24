---
name: omics-meta-tables
description: Use when filling Omics meta_*.tsv from rawdata deliveries.
version: 0.1.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [omics, meta-tsv, snakemake, rnaseq, data-intake]
---

# Omics meta_*.tsv filling

Fill the per-project `meta_<workflow>.tsv` (e.g. `data/meta_RNAseq_*.tsv`)
from a rawdata delivery so the Omics pipeline can consume it. The format is
NOT free-form: the repo defines it, and a hand-invented column set breaks
MetaUtil.py parsing silently.

## When to Use

- A rawdata delivery (fastq.gz + raw_md5.txt) arrived and its
  `data/meta_<workflow>*.tsv` is empty or missing.
- An existing meta table must be checked against (or conformed to) the
  workflow's expected schema.

## Procedure

1. Locate the schema BEFORE writing anything, in this order:
   - `/data/16T/luosg/workflow/Omics/assests/test/meta_<workflow>.tsv` — the
     exact column header to copy verbatim (RNAseq:
     `sample_id organism group data_id design fastq_1 fastq_2
     contaminated_organism`; other workflows differ — read the right one).
   - `/data/16T/luosg/workflow/Omics/assests/test/meta_tsv_filling.md` — the
     filling guide: design modes (group-style for RNAseq/MERIP: sample_id
     minus replicate suffix; ctrl_TAG/exp_TAG compare-style for PeakCalling),
     pitfalls, validation awk snippets.
   - `/data/16T/luosg/workflow/Omics/src/common/util/MetaUtil.py` (+
     `SmkUtil.py` `resolve_genome`) — the parser's truth: required columns,
     `DESIGN_PATTERN`, valid organism aliases (human/hg38→GRCh38,
     mouse/mm39→GRCm39, mulatta/rhemac10→Mmul_10 …).
2. Enumerate the rawdata dir (file listing via search_files +
   `raw_md5.txt`): one row per sample; `data_id` is the run/accession id
   parsed from filenames. Filename shapes differ by source — provider
   deliveries use `<data_id>-<sample>.R1.raw.fastq.gz`/`.R2`, SRA dumps use
   `<data_id>_1.fastq.gz`/`_2` — map rows by the pattern actually present,
   never assume one shape. Non-fastq artifacts (download logs, md5 lists)
   stay out of the table. fastq_1/fastq_2 are ABSOLUTE paths; single-end
   leaves fastq_2 EMPTY (never "NA"/"none").
   When pairing with `assests/test/gen_meta.py`: the R1/R2 read tag must
   anchor to the END of the filename stem — a replicate digit inside the
   sample name (`-S2_2`, `_sh1_1`) matches a non-anchored read-tag regex
   first and dumps BOTH mates of a pair into the R2 bucket, doubling the
   sample count as fake single-end. Anchor the tag (only lane tails like
   `_001` or `.raw` may follow it). After any pairing change, sanity-check
   unit count = file count / 2 for PE deliveries, and regression-test the
   accepted shapes together: `_R1/_R2`, `_1/_2`, `.R1/.R2`, `_R1_001`,
   `X_2.R1.raw.fastq.gz`, plus a tag-less SE name that must stay SE.
3. Fill `group` and `design` from the sample-name structure (replicate
   suffixes `_1/_2` strip off; meaningful numbers like `10nM` stay).
   Multi-chain workflows (DR = DNA chain + RNA chain + joint module): the
   meta is the UNION of both parent workflows' columns plus `data_type`.
   Chain routing keys off `data_type` ALONE (DNA row -> DNA chain, RNA row
   -> RNA chain); `design` keeps the project-wide `ctr_TAG`/`exp_TAG`
   meaning (control/experiment — matched normal/tumor pairs on DNA rows)
   and must never encode chain membership. Never assume DNA means WES:
   fill `assay` (WGS/Exome/Panel) when known and leave it empty otherwise —
   consumers derive tool method (CNVkit --seq-method) and capture-region
   targets from it, and an empty cell must not trigger exome behavior.
   Cross-type design pairs (DNA ctr vs RNA exp) are ignored downstream; the
   joint module's evidence pairing is by SAMPLE NAME: a DNA row and a RNA row
   sharing the same sample_id are one biological sample assayed twice and
   form one pairing (a config map overrides when the names differ).
   Sample identity is (sample_id, data_type): the same name under two
   data_type rows is ONE sample assayed twice — never a duplicate and never
   a replicate-merge; duplicate detection and replicate numbering are scoped
   WITHIN one data_type. gen_meta.py enforces the same scope (its -1/-2
   renaming fires only within one data_type) and accepts per-dir data_type
   tags (`-d /path/Rawdata=DNA` / `=RNA`) — name-keyed maps cannot
   disambiguate same-named samples across data_types.
4. Fields not derivable from the delivery (organism, contaminated_organism)
   stay EMPTY — do not mine provider PDFs to guess species, do not fill
   placeholder values. The user explicitly prefers an honest empty cell over
   inferred content; resolve_genome would reject a wrong alias anyway, and
   pandas treats NaN design as "skip" so empties are safe downstream.
5. Validate with the repo's own checks before reporting: md5 (`md5sum -c
   raw_md5.txt`), path existence, no duplicate sample_id WITHIN one
   data_type (same name across data_type is the joint-module pairing, keep
   it), design tally
   (snippets in meta_tsv_filling.md). Report the table plus what was left
   empty and why. Scope discipline: when the instruction is precise (e.g.
   "fill fastq_1/fastq_2"), do exactly that plus these lightweight checks and
   NOTHING more — never bolt on unrequested verification (integrity checks,
   probes of files the task did not touch); to this user unsolicited checks
   read as redundant work, not diligence.
