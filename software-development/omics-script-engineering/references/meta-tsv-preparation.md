# Workflow meta TSV Preparation (Omics repo)

Filling a workflow meta TSV from a raw data delivery directory is a small
data task, not engineering — but the requirements are code facts, so check
the right source and verify with the real parser:

1. **Copy the canonical header from `assests/test/meta_<Workflow>.tsv`,
   never invent column names.** The repo ships a per-workflow template plus
   `assests/test/meta_tsv_filling.md` (column semantics, design rules,
   validation awk one-liners) — the template header IS the spec. Bulk
   RNAseq: `sample_id / organism / group / data_id / design / fastq_1 /
   fastq_2 / contaminated_organism`, one row per sample, `data_id` = the
   sequencing ID from the delivery filename (one per FASTQ pair),
   `sample_id` = biological name. Semantic columns (`design`, `group`,
   `organism`) must be parsed by EVERY `prepare_*_meta` path (fastq,
   bam+pbi, bam+bai, ms, scRNAseq) — a column parsed only on the fastq path
   silently disappears for BAM-based workflows (Fiberseq/PacVar), and
   design-gated analyses then register nothing with no error. Keep the
   parsing in ONE shared helper (e.g. `_parse_design`) all paths call.
   Cross-check against the parser
   `src/common/util/MetaUtil.py`: `run()` dispatches on the literal column
   names `fastq_1`/`fastq_2`, and `prepare_<type>_meta()`'s `required` set
   plus `setattr` loops name the rest — an invented column (`condition`,
   `fastq_r1`) is silently dropped, not an error. scRNAseq requires
   `sample_id, fastq_dir, sample_prefix`; Fiberseq-style needs `sample_id,
   data_id, design, bam, pbi`. design semantics per the filling guide:
   grouping workflows take sample_id minus replicate suffix (`DMSO_1` →
   `DMSO`); comparison workflows take `ctrl_TAG`/`exp_TAG` matched by
   token intersection in `build_design_pairs()`. Group names feed output
   PATHS (`{ctr_group}_vs_{exp_group}/...`), so take them from a `group`
   column whenever possible — the design-tag fallback derives the group as
   the tag with `_`→space, injecting spaces into path components, and an
   EMPTY `group` column makes both arms derive as the SAME contrast name
   (design `exp_Test` + `ctr_Test` both yield group `Test`, pooling IP and
   Input samples into one group), so the derived comparison is
   `Test_vs_Test` with `groups: [Test, Test]` and `MetadataUtils.run()`
   aborts with `duplicate group name`. Fix = fill distinct arm names per
   comparison in the `group` column (e.g. `IP_Test`/`Input_Test`) or
   hand-fill the config comparisons block; the group names feed output
   paths, so use path-safe distinct names. The repo's
   `assests/test/meta_<Workflow>.tsv` doubles as the column template AND
   the workflow test fixture — an empty `group` column there fails the
   test suite with exactly this error.
2. **One row per sample directory; `sample_prefix` = the common filename
   stem** (everything before `_S\d+_L\d+`). Point `fastq_dir` at the
   per-sample directory — the parser scans it, matches files by prefix, and
   auto-symlinks single-lane / cat-merges multi-lane R1/R2.
   Generator CLI facts (`assests/test/gen_meta.py`): `-d/--search-dir`
   must be REPEATABLE and accumulate (`nargs="+"` with the default store
   action silently keeps only the LAST `-d` — write `action="extend"`),
   and a dir listed twice or nested inside another scanned dir must dedupe
   by resolved path / file pair so one FASTQ is never collected twice.
   Duplicate data_id across dirs (same sample name in two assay dirs):
   identical file pairs drop silently; DISTINCT files sharing a base name
   get numbered suffixes over the WHOLE collision group in scan order —
   first `-1`, then `-2`, …; a name that occurs once is never renamed, and
   a generated name may never steal a name occurring later in the scan
   (pre-reserve every base name before suffixing). The emitted id becomes
   the sample_id too, so every `--*-map` lookup must accept the EMITTED id
   (a map keyed by the colliding base name cannot disambiguate the rows).
3. **Write only index R1/R2 into the meta.** I1/I2 index reads and
   `.md5.txt` files stay out — the fq_pattern matches only `_R1_/_R2_`, so
   listing them is noise, and cellranger count takes only R1/R2.
4. **Use an organism spelling `resolve_genome()` knows** (checked in
   `src/common/util/SmkUtil.py`; e.g. `mulatta` → `Mmul_10`) — all rows must
   resolve to ONE genome, or node.py raises at registration.
5. **Leave any undeterminable column EMPTY (`organism`, `design`, `group`,
   `contaminated_organism`) rather than inventing or inferring it.** Check
   the delivery's own documents once — report.pdf via `pdftotext`, the
   rawdata.txt QC table, the md5 manifest — and if the fact is not stated
   there, write the empty column and flag the gap in the report for the
   user to fill. Do NOT cascade into exploration to infer it (conda env
   probing, reference-genome dirs, species-classification runs): an empty
   cell is a one-character fix later; a wrong or delayed guess blocks the
   whole registration (`resolve_genome` raises on unknown aliases, and all
   rows must resolve to ONE genome).
6. **Verify with the real parser, not a re-read of the TSV:** construct
   `MetadataUtils(outdir=<scratch>, meta=<tsv>)` and call the workflow's
   `prepare_*_meta()` in a throwaway outdir, then assert every sample got
   `layout=PE/SE`, resolved organism, and a `cellranger_input_dict` entry;
   when the workflow gates analyses on comparisons, also assert `design`/
   `group` landed on the samples and `build_design_pairs()` yields the
   expected pairs.
   Probe facts: the `MetadataUtils` constructor loads nothing —
   `samples_dict` fills only inside `run()` and `build_design_*()` on a
   fresh instance returns empty. To see the derived design, call `run()`
   (catching the validation `ValueError` it may raise) and print
   `mu.column_design`: the error names the offending
   `design.<scope>.comparisons.<name>` entry and `column_design` shows the
   whole derived groups/comparisons dict in one look.
   Run it with `-u` and expect minutes when multi-lane samples force real
   cat-merges of large FASTQs — that is the verification working, not a
   hang; cap with `timeout` and judge success from the per-sample log
   lines. Skip the full `run.py --dry-run` — it wants a full env (conda
   prefix or `--sdm`) and blocks on reference-genome resolution long before
   it proves anything about the meta.
7. **Invoke the env's Python by absolute path**
   (`~/miniforge3/envs/smk/bin/python`) instead of `conda activate` —
   activation has crashed under non-interactive shells; the direct
   interpreter is equivalent for pure-Python entry points. Entry points that
   SPAWN sibling binaries (run_module.py -> `snakemake`, wrappers -> tools)
   are NOT covered by the absolute python: the env's bin must also be on
   PATH (`PATH=~/miniforge3/envs/smk/bin:$PATH <env>/bin/python ...`) or the
   child dies with `Command not found: 'snakemake'`. (The first
   conda-env listing a package may still lack its import deps — probe with
   `import numpy, pandas, scipy` per env before choosing one.)
