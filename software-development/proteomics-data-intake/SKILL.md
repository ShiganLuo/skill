---
name: proteomics-data-intake
description: Use when verifying or repairing proteomics data deliveries.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [proteomics, prid, download, integrity, thermo-raw, data-delivery, tmt]
    related_skills: [snakemake-run-triage, workflow-container-runtime, omics-script-engineering]
---

# Proteomics Data Intake

Accept a delivered mass-spec dataset (PRIDE archive download or provider
hand-off), verify every file BEFORE the first pipeline run, and repair
damage by re-downloading from the delivery manifest. Never repair a corrupt
binary file in place — always re-fetch and swap.

## When to Use

- A new dataset (raw files + search sidecars) landed and a pipeline is
  about to consume it.
- The user asks how to quickly check whether files are damaged.
- Damaged files must be re-fetched from PRIDE/manifest URLs.
- The user asks what a delivered file is (quant type, fraction, plex) and
  the answer is derivable from the delivery naming (see
  `references/pride-delivery.md`).

## Procedure

1. **Manifest audit first (instant).** Deliveries carry a manifest with
   per-file byte sizes (PRIDE `*_download.tsv`: fileName / fileType /
   fileSizeBytes / url). Compare EVERY file's size to the manifest before
   doing anything else — a mismatch is instant proof of truncation and the
   delta is the missing-byte count. Sidecar files (pepXML etc.) get audited
   too; one truncated file usually means the whole transfer batch is suspect.
2. **Integrity gate before the first pipeline run.** Run
   `scripts/check_raw_integrity.sh <data dir>` (two levels: tail-structure
   heuristic <1s/file, then a ThermoRawFileParser metadata-only parse
   ~5s/file — the same reader the pipeline uses). Only parse-level OK is
   trustworthy; the tail check is a screener. `-n` for the screener alone
   on huge batches, then parse only the suspects.
3. **Repair by re-download.** For each damaged file: fetch from its manifest
   URL with `scripts/seg_fetch.py <url> <dest>.new <expected_bytes> 8`
   (segmented parallel Range download, per-segment resume, size-verified
   before it writes the final name). Then re-run the integrity check on the
   `.new` files, and only after both checks pass `mv` them over the
   originals. Clean up `.part`/`.seg*`/`.new` leftovers — stray files in a
   data dir break glob-based pipeline inputs.
4. **Re-audit and report.** Re-run the manifest audit over the whole
   directory (expect zero mismatches), then report: what was broken, byte
   deltas, download speed/time, every verification result, and the exact
   fix. Distinguish verified facts from heuristic suspicion.

## Reference

- `references/pride-delivery.md` — PRIDE manifest/API quirks, download
  throttling, and delivery filename decoding (TMT/plex/fraction).
- Structural validation theory (why tails and parsers, not checksums of the
  bytes on disk): the `scientific-file-integrity` reference inside the
  `snakemake-run-triage` skill.

## Pitfalls

- ThermoRawFileParser's `-i: specify a valid RAW file location` is what you
  get when the path is INVISIBLE INSIDE THE CONTAINER (missing `--bind`),
  not when the file is bad — `test -e` in-container before believing it.
- PRIDE's API `checksum` field is empty for most deposits — do not wait for
  MD5s. Exact byte size vs the manifest + a successful authoritative parse
  is the verification chain.
- Never download over the original path, even with `curl -C -` resume: a
  second interruption leaves a file that is neither old nor new. Stage to a
  `.new` name and swap only after verification.
- A Range request answered with HTTP 200 (not 206) means the server ignored
  the range and sent the whole file — appending that corrupts the segment;
  restart the segment from scratch.
- Single-connection downloads from `ftp.pride.ebi.ac.uk` are throttled to a
  few hundred KB/s; 8 parallel Range segments run ~10x faster. Check
  `Accept-Ranges: bytes` before building segments.
- The first failing file a pipeline reports is scheduling order, not the
  damage list — one corrupt file among siblings almost always means the
  transfer batch as a whole. Audit all before reporting scope.
