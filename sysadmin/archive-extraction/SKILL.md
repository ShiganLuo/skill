---
name: archive-extraction
description: Use when extracting or decompressing archives recursively.
version: 0.1.0
author: hermes-agent
license: MIT
metadata:
  hermes:
    tags: [archives, compression, bulk-io, shell]
    related_skills: [proteomics-data-intake, single-cell-data-intake]
---
# Archive extraction & bulk decompression

Extract archives recursively (gzip/pigz, tar, zip, 7z, rar) across a directory tree — including multi-hundred-GB deliveries that run longer than a chat session.

## When to Use

- "Extract/unzip/decompress everything under this directory" (recursive, any archive format).
- Bulk gunzip of data deliveries (.gz/.bam.gz trees) before analysis.
- A long-running extraction must survive terminal timeouts or session disconnects.

Not for: single-file format conversion, editing archive contents, or password-protected archives.

## Procedure

1. Survey in one call before extracting anything: archive count, total compressed size, free space at the destination (`df -h`). The total decides the whole approach — a few MB is a foreground one-liner; hundreds of GB on HDD is an hour-long background job.
2. Deliver the simplest command that works (see Recipes) and run it. Do not wrap a simple extraction in a script, lock files, or verification frameworks unless the run is long or the user asks — extra machinery on a simple task reads as slowness.
3. Pick the tool: `pigz` for .gz (multithreaded; validates CRC during decompression, so a clean exit implies intact output), `tar -xf` for the tar family, `unzip` for zip, `bsdtar` or `7z` for mixed/unknown types.
4. Runs longer than ~2 minutes: start with `terminal(background=true)`, then confirm the job is alive and producing output (log lines or growing output files) across two calls. If the session may disconnect and the job must survive it, hand the user a `nohup`/tmux one-liner to run themselves instead of owning the job in-session.
5. Keep archives by default (`pigz -dkf` / `gzip -dk`). Deletion is irreversible and delivery MD5 manifests checksum the .gz files. Offer a delete pass afterwards to reclaim space; never make deletion the default.
6. Verify when done: output count matches archive count, every output non-empty, spot-check a file type; `samtools quickcheck` for `*.bam`. Report totals and remaining disk.

## Recipes (tested)

Recursive extract tar.gz in place (each into its own directory):
```bash
find DIR -type f -name '*.tar.gz' -exec sh -c 'tar -xzf "$1" -C "$(dirname "$1")"' _ {} \;
```

Mixed formats, spaces/unicode-safe:
```bash
find DIR -type f \( -name '*.tar.gz' -o -name '*.tgz' -o -name '*.tar.bz2' -o -name '*.tar.xz' -o -name '*.tar' -o -name '*.zip' \) -print0 |
while IFS= read -r -d '' f; do
  case "$f" in
    *.zip) unzip -oq "$f" -d "$(dirname "$f")" ;;
    *)     tar -xf "$f" -C "$(dirname "$f")" ;;
  esac
done
```

Bulk gunzip keeping originals (use `-P2` on HDD, `-P4` on SSD):
```bash
find DIR -type f -name '*.gz' -print0 | xargs -0 -n1 -P2 pigz -dkf -p4
```

Nested archives (archive inside archive): rerun the extraction loop until no archives remain, or use `dtrx -r`.

Resumable bulk gunzip with logging and locking: `scripts/bulk_gunzip.sh` — usage `bash scripts/bulk_gunzip.sh <ROOT_DIR> [keep|delete]`. Skips files already marked OK in the log, overwrites partial outputs on rerun.

## Pitfalls

- xargs does NOT substitute `{}` unless `-I{}` is given: `xargs -0 -n1 bash -c '...' _ {}` hands the script the literal string `{}` as $1 and the real path as $2, so every item fails on a nonexistent file named `{}`. Drop the trailing `{}` (the item lands in $1) or switch to `-I{}`.
- Never run bulk I/O in a foreground terminal call — a tool timeout kills the whole process group mid-write and leaves truncated outputs with no error at the data. Multi-minute work goes to `terminal(background=true)`.
- Interrupted decompression leaves a truncated output and no completion marker; pigz cannot resume a partial stream. Rerun with `-f` to overwrite, and track completed files by a logged OK line so reruns skip them.
- `process_manage` wait is capped at ~180s per call — it cannot babysit an hour-long job. Poll occasionally or hand the job to the user.
- The harness rejects `setsid`/`nohup`/`disown` wrappers inside foreground terminal commands. For jobs that must survive a session disconnect, give the user the nohup/tmux command to run themselves.
- `gzip`/`pigz -d` removes the .gz by default. Default to `-k` and say so; deleting delivery originals unprompted destroys the only copy and breaks MD5 manifests.

## User preferences

- Simple operation, simple reply: survey once, give the working one-liner, run it. Scaffolding (scripts, resume logic, locks) only for runs that are long or genuinely interrupted.
- When the user asks for commands to run themselves, answer with the commands plus at most a few note lines — no narration of what was tried, no recap of the session.
