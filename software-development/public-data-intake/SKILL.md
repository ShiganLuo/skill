---
name: public-data-intake
description: Use when downloading public SRA/GEO data for a pipeline run.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [sra, geo, ena, download, metadata, omics, pipeline, intake]
    related_skills: [gated-network-egress, omics-script-engineering, partial-data-testing]
---

# Public Data Intake

Download public sequencing data (SRA/GEO/ENA) and stage it for an Omics
workflow run using the repo's own intake tooling
(`Omics/src/download/`) — never ad-hoc curl lists. Standing user rules:
data lands in `/data/16T/Data/<project>/`; when a GEO accession is given,
collect sample info with `GEO_soft.py` first.

## When to Use

- The user asks to download public sequencing data to test or run an Omics
  workflow ("下载一批…数据,测试…流程").
- A GSE/SRA accession is provided as the data source for a pipeline run.

## Procedure

1. **Metadata before bytes.** GEO id given:
   `python src/download/GEO_soft.py <GSE> -o <project>/GEO_soft --keep-soft`
   → `parsed/<GSE>_SRA.tsv` (per-run: gsm, srr, library_layout, size_mb,
   fastq_ftp) and `parsed/<GSE>_GSM.tsv` (sex/tissue/strain
   characteristics). Pick the batch from these tables. No GEO id: query
   the ENA portal API (`result=read_run`, fields incl. fastq_ftp,
   fastq_bytes, library_layout) to enumerate candidates. Pick runs from
   ONE sequencing platform per workflow run — the aligner preset
   (e.g. Params.minimap2.preset map-ont vs map-hifi) is global, not
   per-sample.
2. **Download with `sra_download.py`**: build a tab-separated meta with
   header `SRR<TAB>Layout` (PAIRED/SINGLE from the run table), then
   `python src/download/sra_download.py --meta <meta> --srr-col-name SRR
   --lib-col-name Layout -o <project>/fastq --method curl --jobs 4`.
   Files land `<outdir>/<SRR>.fastq.gz`; the script md5-verifies each
   file, skips complete ones, and retries — safe to rerun after a partial
   batch. The GEO_soft.py run table also carries fastq_ftp basenames —
   use those for the pipeline meta filenames.
3. **Layout**: keep the intake self-contained in
   `/data/16T/Data/<project>_<GSE>/` — `fastq/`, `GEO_soft/`,
   `download_meta.tsv`, and the pipeline meta TSV together.
4. **Pipeline meta TSV** for `run.py -m`: columns `sample_id, data_id,
   design, group, fastq_1, fastq_2, organism`. ONE ROW PER RUN: same
   `sample_id`, `data_id` = SRR → the framework cat-merges a sample's
   runs into one staged file. Single-end: set `fastq_1` only (staged as
   `<sample>.single.fq.gz`, matching minimap2's default suffix lookup).
   `organism` resolves via SPECIES_TO_GENOME ("Mus musculus" → GRCm39,
   "mouse" also works). `design` matches `^(ctr|ctrl|exp)_(.+)$` when
   groups matter downstream.
5. **Run and verify**: `run.py -m <meta> -w <WF> -o <outdir> --sdm -t N
   --log <writable>.log` (put TMPDIR under /tmp; the log path's parent
   dir must exist and be writable). Verification checklist:
   - every file node.py registers for the workflow exists and is
     non-empty (the registered list is the deliverable contract);
   - per-sample BAM primary reads == the run table's read_count (proves
     the multi-run merge lost nothing — check `samtools flagstat`, the
     "primary" line, secondary alignments excluded);
   - run log has zero error/failed lines;
   - batch sanity against known labels (e.g. sexcheck calls vs the GSM
     sex column) — a QC metric that contradicts the metadata is a
     finding to report, not to suppress.
   When the user scopes verification to "跑一次测试模式即可" / no
   real-data validation, `run.py --test <wf>` per affected workflow (run
   from a scratch cwd with `-o <scratch>`) is the complete acceptance bar.

## Pitfalls

- `sra_download.py` takes `--jobs`; `-j` is not a valid short flag and
  kills the run after startup.
- ENA sometimes serves a SINGLE-layout run only as `<SRR>_1.fastq.gz`
  (no plain `<SRR>.fastq.gz`) — the downloader falls back automatically,
  but write the pipeline meta filenames from the run table's fastq_ftp
  basenames (or list the download dir after download), never from
  assumed naming.
- Pipeline meta fastq paths must exist at staging time or the sample is
  skipped with only a warning ("have no fastqs, skip it") — finish the
  download before invoking run.py.
- A sample's sex/tissue truth lives in the GEO sample characteristics
  (`parsed/<GSE>_GSM.tsv`); keep it for post-run sanity checks instead of
  re-deriving labels from file names.
- Python network tools (GEO_soft.py, sra_download.py internals) stall
  behind gateways that drop post-quantum TLS handshakes while curl works —
  see gated-network-egress for the OPENSSL_CONF fix.
