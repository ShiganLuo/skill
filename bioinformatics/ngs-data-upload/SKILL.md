---
name: ngs-data-upload
description: Use when submitting raw sequencing reads to NCBI SRA.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [bioinformatics, ngs, upload, sra, ncbi, aspera, ftp, submission]
    related_skills: [ngs-data-download]
---

# NGS Raw Data Upload / Submission

Submit raw sequencing reads (FASTQ/BAM/CRAM) to NCBI SRA. Download side: `ngs-data-download` skill.
User-facing wiki copy of this workflow lives at `Wiki/ScienceEngineering/BioScience/Bioinformatics/Database/NCBI/SRA数据提交.md`.
Procedures below are from NCBI official docs (sra/docs/submitportal, about/sra, submitfiles, sra-data-submission-standards); the transfer commands follow the documented syntax — run `ascp`/`lftp` against a real preload folder before trusting a first batch in anger.

## When to Use

- Paper/data-availability asks: "把原始数据传到 NCBI / 上传 SRA / 提交测序数据"
- Batch depositing fastq for a study, or adding runs to an existing BioProject
- NOT for: downloading (see ngs-data-download), assembled genomes (GenBank/WGS — different portal), processed matrices (GEO)

## Overall Flow (5 steps)

1. NCBI account → https://submit.ncbi.nlm.nih.gov/subs/sra/ (SRA Submission Portal Wizard). Email: avoid 163/QQ — NCBI mail may not arrive.
2. New Submission → BioProject (new or existing PRJNA) → register BioSample (one row per sample; pick the right package: Microbe / Human / Plant / …).
3. Fill the SRA Metadata TSV (official template). Key columns:
   `biosample_accession, library_ID, library_strategy, library_source, library_selection, library_layout, platform, instrument_model, filetype, filename, filename2`
   - library_strategy: WGS / RNA-Seq / AMPLICON / OTHER …; library_layout: single / paired; filetype: fastq (or bam/cram)
4. Upload data files into a preload folder (see below).
5. Back in the portal: select the folder → Continue → Submit. Processing takes 1–3 days → SRP/SRR accessions. Release date = after expected publication.

**Parallelize**: BioSample review takes 1–3 days — submit BioSample first, upload data while waiting.

## Transfer Methods (by data size)

| Scenario | Method | Notes |
| --- | --- | --- |
| <10GB, <300 files | Web drag-and-drop (HTTP) | nothing to install |
| Normal bulk | ascp command line | fastest over long haul |
| ascp unavailable | lftp (FTP) | batch + resume |
| Data already in cloud | S3/GCP import | no local bandwidth |

### Aspera command line

First click **Request preload folder** (once) and download the key file ("Get the key file"):

```bash
ascp -i /path/aspera.openssh -QT -l100m -k1 -d /path/数据目录 \
     subasp@upload.ncbi.nlm.nih.gov:uploads/<你的账号文件夹>
```

- `-i` key file must be an absolute path
- `-l100m` rate cap 100Mbps (raise for big batches), `-k1` resume, `-Q` quiet, `-T` unencrypted (faster)
- `-d <dir>` auto-creates a same-named remote subfolder — THAT subfolder is the preload folder you later select

### FTP via lftp

```bash
lftp -u subftp,<password from portal page> ftp-private.ncbi.nlm.nih.gov
> cd uploads/<你的账号文件夹>
> mkdir my_submission
> cd my_submission
> mirror -R --parallel=4 /path/数据目录/ .
```

## File Rules (violations get rejected)

- Only FASTQ / BAM / CRAM (raw or minimally processed reads). No contigs/assemblies.
- FASTQ: gzip/bzip2 only, **never zip**. BAM/CRAM are already compressed — do NOT wrap in gzip (`.bam.gz` is rejected).
- Per-file <100GB; per-submission <5TB (split larger studies into multiple submissions linked to the same BioProject); ≤1000 samples per submission.
- Filenames must EXACTLY match the metadata `filename` columns (including extension), and must not contain sensitive info (they become public in cloud buckets).
- One preload folder serves ONE submission only. Complete the submission within 30 days — folder and contents auto-delete after 30 days of inactivity.

## Pitfalls

- **Old ascp (3.9.x) SSH handshake failure** (`SSH connection startup failed`): protocol incompatibility with modern servers (seen on ENA; see ngs-data-download's Aspera findings). Don't debug — fall back to lftp.
- **10–15 min visibility delay** after upload before the folder appears in the portal — not a failed upload.
- After selecting the folder the portal lists recognized files — cross-check filename+size against metadata row by row.
- Processed data (matrices, tracks) goes to **GEO**, referencing the SRA accessions — do not re-upload raw data to GEO.
- Frequent bulk submitters: ask sra@ncbi.nlm.nih.gov for a center account ("Center account creation for XML submissions") and drive XML programmatic submission; one-off projects are fine with portal + ascp.
- tar archives are accepted but the portal warns "files missing" while extracting — expected, just continue.

## Related

- Downloading from SRA/ENA/GEO, aria2c/prefetch recipes, ENA Aspera breakage: `ngs-data-download` skill
- GEO metadata via Entrez API: `ngs-data-download` skill, its `entrez-geo-metadata` reference file
