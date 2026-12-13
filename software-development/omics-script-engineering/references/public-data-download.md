# Public Sequencing Data Download (GEO/SRA/ENA)

Acquiring public reads for a test run or analysis with the repo's own
download tools. Destination convention: `/data/16T/Data/<project>/`
(`fastq/` for reads, `GEO_soft/` for metadata, meta TSVs beside them) —
one self-contained project dir per dataset.

## Procedure

1. **Identify the study.** Query the ENA portal API for candidate runs
   (`result=read_run`, fields `run_accession,study_accession,
   experiment_title,instrument_model,library_selection,library_layout,
   fastq_ftp,fastq_bytes,read_count,base_count`; filter tax /
   `library_source=TRANSCRIPTOMIC` / platform; group by study_accession to
   find a batch of samples). `fastq_ftp` names the exact files per run and
   is authoritative for naming in step 4. A GSE accession unlocks step 2.
2. **Collect metadata with `src/download/GEO_soft.py`**:
   `python src/download/GEO_soft.py GSE<N> -o <project>/GEO_soft --keep-soft`
   → `parsed/GSE*_SRA.tsv` (one row per SRR: gsm, srr, library_layout,
   size_mb, read counts) joined with GSM sample metadata (sex/tissue live
   in `sample_characteristics_ch1`). Select the sample batch here.
   Starting from SRS accessions instead (no GSE):
   `python src/download/SRS_metadata.py -g LABEL=ACC1,ACC2 -o <project>/`
   → `sample_metadata.tsv` (per-sample: BioSample, alias, organism, sample
   attributes + a `group` column from `-g LABEL=ACC,...` /
   `--group-file` labels) and `run_metadata.tsv` (per-run: SRR, layout,
   read_count, fastq_ftp/md5/bytes). The ENA filereport endpoint hoists
   `run_accession` to the first column regardless of requested field
   order — validate the returned header as a set, keep its order.
3. **Download with `src/download/sra_download.py`**: write a download meta
   TSV with columns `SRR` + `Layout` (PAIRED/SINGLE, copied from the
   GEO_soft SRA table's library_layout), then
   `python src/download/sra_download.py --meta <tsv> --srr-col-name SRR
   --lib-col-name Layout -o <project>/fastq --method curl --jobs 4 --log
   <project>/download.log`.
   Flat output `<outdir>/<SRR>.fastq.gz` or `<SRR>_{1,2}.fastq.gz`,
   per-file md5 verified, skipped when already complete, failures collected
   to `download_failed.txt` with nonzero exit.
4. **Build the run.py workflow meta from the on-disk file names** (shape
   rules: `references/meta-tsv-preparation.md`). One biological sample =
   many runs → one meta row per run, same `sample_id`, `data_id` = SRR;
   the framework cat-merges multi-run samples into
   `<sample>.single.fq.gz` / `_<1,2>.fq.gz` at staging.

## Pitfalls

- The parallelism flag is long-form `--jobs` only — there is no `-j`
  short flag; argparse rejects it before any download starts.
- ENA stores some SINGLE-layout runs as `<SRR>_1.fastq.gz` with no mate
  (the downloader falls back to it automatically). The run.py meta's
  `fastq_1` path must match the name actually on disk — take names from
  `ls` or `fastq_ftp`, never from an assumed pattern.
- `Layout` is a required column of the download meta unless you pass
  `--default-layout`/`-t`; copy it from the GEO_soft table rather than
  guessing (a SINGLE run annotated PAIRED changes which files are fetched).
- Runs with empty `fastq_ftp` / `fastq_bytes=0` are SRA-only submissions —
  ENA has no fastq to serve and the download 404s; filter them out at
  selection time.
- Host Python HTTPS can stall while curl works (the campus gateway drops
  the post-quantum TLS key share Python's newer OpenSSL sends). Run the
  Python download tools with `OPENSSL_CONF` pointing at a Groups-restricted
  OpenSSL cnf; full recipe: `Omics/docs/server_no_internet_troubleshooting.md`
  §8. curl-based fetches are unaffected.
