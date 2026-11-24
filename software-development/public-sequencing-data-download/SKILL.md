---
name: public-sequencing-data-download
description: Use when downloading public SRA/GEO/ENA data.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [omics, download, geo, sra, ena, test-data]
    related_skills: [omics-meta-tables, workflow-container-runtime, omics-pipeline-design]
---

# Public sequencing data download

Acquire public sequencing data (GEO/SRA/ENA) as pipeline input — test
batches for workflow validation or real project data — with the Omics
repo's own tools under `workflow/Omics/src/download/`, landing fastq in
`/data/16T/Data/<project>/fastq/`. Never hand-roll curl/wget loops over
ENA links: the repo tools carry resume, gzip integrity checks, layout
auto-upgrade, and the campus-portal hijack detector.

## When to Use

- The user asks to download SRA/GEO/ENA data ("下载一批…数据", test data
  for an Omics workflow, or public data for analysis).
- A pipeline test needs real reads and public accessions are named or implied.

## Procedure

1. **Collect the run table first** (never guess accessions from memory).
   With a GEO accession use `src/download/GEO_soft.py`:
   ```bash
   cd /data/16T/luosg/workflow/Omics
   OPENSSL_CONF=<cnf> /home/luosg/miniforge3/bin/python src/download/GEO_soft.py GSE12345 \
       -o /data/16T/Data/<project>/GEO_soft --keep-soft
   ```
   Output `parsed/GSE*_SRA.tsv` has one row per run (gsm, srr,
   library_layout, size_mb, spots, bases) plus merged GSM sample
   characteristics. Without a GEO accession, query the ENA portal API:
   ```bash
   curl 'https://www.ebi.ac.uk/ena/portal/api/search?result=read_run&query=study_accession%3D%22PRJNA…%22&fields=run_accession,experiment_title,instrument_model,library_strategy,library_layout,fastq_ftp,fastq_bytes,read_count,base_count&format=tsv&limit=0'
   ```
   `fastq_bytes`/`read_count` let you size a test batch before downloading.
2. **Select the batch.** Keep ONE sequencing platform per batch — aligner
   presets (map-ont vs map-hifi) are global workflow config. Prefer whole
   samples (every run of a GSM): multi-run samples exercise the framework's
   one-to-many cat-merge. For QC that distinguishes sexes, pick samples
   with known M/F labels so sexcheck has a ground truth.
3. **Build the download meta**: TSV with columns `SRR` + `Layout`
   (PAIRED/SINGLE from the run table), one row per run.
4. **Download** with `src/download/sra_download.py`:
   ```bash
   OPENSSL_CONF=<cnf> /home/luosg/miniforge3/bin/python src/download/sra_download.py \
       --meta download_meta.tsv --srr-col-name SRR --lib-col-name Layout \
       -o /data/16T/Data/<project>/fastq --method curl --jobs 4 \
       -l /data/16T/Data/<project>/download.log
   ```
   Files land flat as `<outdir>/<SRR>.fastq.gz` or `<outdir>/<SRR>_{1,2}.fastq.gz`;
   the tool retries, resumes, gzip-tests, and aborts on captive-portal
   payloads. Run it in the background — batches take tens of minutes.
5. **Reconcile actual file names before writing the pipeline meta.** Compare
   the on-disk names against ENA `fastq_ftp` (or the download log); see the
   naming pitfall below.
6. **Build the run.py meta** per the omics-meta-tables skill (column set,
   design rules, organism aliases). For public data `data_id` = run
   accession; when one sample has several runs, several rows share one
   `sample_id` and the framework cat-merges them into
   `<sample>.single.fq.gz` (SE) or `<sample>_{1,2}.fq.gz` (PE) — exactly
   the shapes aligner modules consume by default.

## Pitfalls

- **Python HTTPS stalls on this network while curl works** (TLS handshake
  or read timeout on URLs curl fetches in seconds): Python's bundled
  OpenSSL ≥3.5 offers the X25519MLKEM768 post-quantum key share by
  default and the campus gateway drops that larger ClientHello — curl's
  older OpenSSL never triggers it. Run every requests/urllib-based tool
  with `OPENSSL_CONF=` pointing at `templates/openssl_classic.cnf` (this
  skill), which restricts `Groups = X25519:P-256:P-384`; harmless on
  healthy networks. Diagnostic signature: curl OK + requests/urllib
  timeout on the same URL. Also applies to conda fetching packages inside
  an apptainer `%post` (workflow-container-runtime).
- **ENA serves single-end runs as `<SRR>_1.fastq.gz` alone** — no plain
  `<SRR>.fastq.gz`, no mate 2. Never hardcode the name pattern into a
  pipeline meta; take names from `fastq_ftp` or the download log, and
  remember `fastq_2` stays EMPTY for SE (never "NA").
- **GEO's SRA RunInfo ships empty fastq_ftp/fastq_md5/size columns** — it
  is SRA-side metadata. Get URLs, bytes, and md5 from the ENA portal API
  (`result=read_run`, fields `fastq_ftp,fastq_bytes,fastq_md5`) when you
  need to plan disk or verify.
- **Finalize the pipeline meta only after the download finishes** and
  verify the on-disk fastq count/names against it first — a meta row
  pointing at a still-in-flight or differently-named file either gets
  silently skipped at staging or merges incompletely.
- The tool's short `-j` does NOT exist — the parallel flag is `--jobs`.
  `--method` choices: `curl` (ENA https, the default to reach for),
  `ascp` (needs `--key`), `sra` (SRA toolkit), `globus`, `aria2c`.
