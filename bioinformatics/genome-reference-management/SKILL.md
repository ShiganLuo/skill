---
name: genome-reference-management
description: Use when building/wiring/moving genome reference indexes.
tags: [bioinformatics, genomics, reference, star, index, snakemake, omics]
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [bioinformatics, genomics, reference, star, index, snakemake, omics]
    related_skills: [omics-workflow-data-prep, snakemake-config-modification]
triggers:
  - user asks to build an index (STAR, hisat2, bwa-mem2, bowtie2, minimap2) for a reference genome
  - user asks to fill index paths into Omics workflow configs
  - user renames, moves, or migrates reference genome / Database resources
---

# Genome Reference Management

## When to Use

Building shared aligner indexes for Database reference genomes; filling index paths
into Omics configs; renaming/moving/migrating reference resources. For preparing a
single workflow run (samples, meta.tsv), see `omics-workflow-data-prep`.

Maintain the shared reference Database and wire its resources into Omics workflow
configs. Shared indexes are built ONCE per genome build and referenced by many
configs.

## Database layout

`/data/16T/Database/Reference/<species>/<source>/<build>/` — one dir per genome build:
the genome FASTA plus derived resources; aligner indexes live in per-tool subdirs next
to the FASTA (`star/`, `hisat2/`, `bwa_mem2/`, `bowtie2/`, minimap2 `.mmi`, plus
`*.fai`/`.dict`). Special-purpose libraries (famdb TE libs, HLA, tRNA/mimseq refs) are
NOT genome references — never build genome indexes for them.

## Procedure

1. **Inventory first**: list genome FASTAs; for each build check which index dirs
   already exist and are complete (STAR completeness = `Genome`, `SA`, `SAindex`;
   `sjdbInfo.txt`/`exonInfo.tab` present = built with GTF). Reuse a complete index —
   never rebuild what exists.
2. **Provenance check** of existing indexes: `genomeParameters.txt`'s first line
   records the original command (inputs, params, tool version). Paths inside are
   historical build paths — location drift is fine if it is the same build content.
3. **Build** the missing indexes (STAR recipe: `references/star-index-recipe.md`).
   One build per genome in parallel; ~25–30 GB and 30–60 min per mammalian genome.
   Record per-build `OK/FAIL` lines in a status file — a script exit code alone does
   not say WHICH genome failed.
4. **Wire configs**: set `genome.references.<build>.<index_field>` in every config
   whose subworkflow consumes it (grep the field name in `subworkflow/` and
   `modules/`) and whose reference entries carry the field. Key by BUILD name: the
   same Database path goes into every config referencing that build.
5. **Verify**: reload each edited config (JSON parses, values correct), confirm index
   dirs exist on disk.

## Relocating / renaming Database resources

1. Before `mv`: grep the package's inner files for absolute paths. Relative names
   (like `reference.json`'s `input_fasta_files`) make the move safe; build logs such
   as `genomeParameters.txt` hold historical provenance paths — harmless, leave them.
2. After `mv`: find live references with ripgrep scoped to code/config via `file_glob`
   (`*.{json,smk,py,yaml,yml,md,sh,tsv,csv}`) — plain `grep -rn` over the Reference
   tree times out on multi-GB FASTAs. Update every live hit.
3. Historical run logs (`log/*.log`) are records of past runs — do not rewrite them.

## Always-on rules

- **cellranger packages are not workflow indexes**: a dir shaped `reference.json` +
  `fasta/` + `genes/` + `star/` is a cellranger mkref package (consumed via
  `cellranger_ref_dir`); its `star/` was built with cellranger-specific params
  (`genomeChrBinNbits 18`, `genomeSAsparseD 3`, fixed `limitGenomeGenerateRAM`).
  Never repoint `star_index_dir` at it or move/merge it with workflow indexes — the
  two coexist under one build dir.
- **Index fields are keyed by BUILD name** — one shared index per build, identical
  path in every config. Never create per-config copies.
- **Always index with the build's annotation GTF** even when a config entry has
  `gtf: null` (variant-calling configs): the index is shared per build and RNA-type
  configs need the junctions.
- **JSON config bulk-fill safety**: round-trip before editing — `json.loads` →
  `json.dumps(indent=2, ensure_ascii=False)` with trailing newline → `diff` against
  the original. Edit programmatically only if the diff is empty (or only the intended
  lines); otherwise the write silently normalizes formatting (e.g. multi-line empty
  dicts) and pollutes the git diff. After writing, `git diff` again to separate your
  hunks from any concurrent editor's.

## Pitfalls

- **Silent build log ≠ stuck build**: STAR's "sorting Suffix Array chunks..." phase
  can look frozen for an hour. Measure CPU ticks delta from `/proc/<pid>/stat` over
  ~30 s (100 ticks/s/core) plus `write_bytes` delta: active CPU = progressing, flat
  zero = genuinely stuck. Check liveness before killing or restarting.
- **Grep timeouts on data trees**: searching for stale path references over the
  Reference tree or data dirs hits multi-GB FASTAs/BAMs and hangs; scope content
  searches to code/config globs and use ripgrep-backed tools.
