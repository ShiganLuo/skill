# Output completeness: declared outputs must match reality

Output files carry no completeness marker — every failure mode below is a
declared-output vs actually-written mismatch. Gate on filesystem reality,
not on log lines.

## Partial outputs from killed runs

A killed run leaves PARTIAL outputs that mtime triggers treat as done — the
producing rule is skipped and the consumer fails on the truncated file.
After killing a run mid-output, delete that run's partial outputs before
relaunching.

## Snakemake deletes written-but-incomplete outputs

Snakemake DELETES declared outputs a failed job already wrote, so a tool
that writes some-but-not-all declared outputs loses the written ones too (a
"Saved X" log line then contradicts the filesystem): every code path —
including degenerate ones like zero-results — must emit EVERY declared
output, empty files carrying the real header.

## Run-block references must match declarations

Run-block references (`output.<name>`) must match the declarations exactly
or the job dies with AttributeError at start.

## Silent zero-parse success

A parsing or join step that matches nothing (header detection that never
fires, mismatched contig names, an annotation that does not overlap) still
exits 0, so the wrapper echoes success and the module delivers 0-byte or
header-only artifacts that snakemake then treats as done — before
registering or building on any delivered artifact, require nonzero rows
(`grep -vc '^#' <file>`); the wrapper's success echo proves only that the
shell chain exited 0, not that any record parsed.

## Declared output nothing produces

A filename existing only in the `output:` block and node.py while no code
writes it (a report deliverable named at design time and never implemented):
every analysis logs DONE and exits 0, then snakemake fails the job with
"Missing output files". Before declaring a derived/report file, grep the
producer script for the output basename; if no writer exists, add one that
fires UNCONDITIONALLY at the end of the script (walking whatever the run
actually produced) so zero-result and skip-flag paths emit it too, or
re-point the declaration at a file the script really writes.

## Layout gap: tool writes files but not in the declared SHAPE

Re-pointing outputs to a nested layout the tool does not natively emit
(per-sample `<outdir>/<sid>/<sid>.cnr` when the tool dumps every sample flat
into one `--output-dir`) makes every run die with "Missing output files".
Stage the tool run into a scratch subdir under the module outdir, then
relocate per sample and drop the staging dir — three rules:

1. The relocation lines go INSIDE the generated .sh receipt script (after
   the tool command: `mkdir -p`, a `for f in ...; do mv ...; done` loop,
   `rm -rf <staging>`), never as Python shutil calls in the run block —
   every file-moving side effect must reproduce from the saved receipt
   alone.
2. The per-sample glob must match the tool's ACTUAL output naming,
   enumerated from its docs or an observed run — tools mix separators
   within one output set (CNVkit tables are `<sid>.<ext>` but plots are
   `<sid>-scatter.png` / `<sid>-diagram.pdf`, so a `sid + "."`-only glob
   leaves the plots to be destroyed by the staging `rm -rf`): match
   `"<sid>."*` AND `"<sid>-"*`, prefix-anchored so sample E14-1 never
   swallows E14-10's artifacts, with `[ -e "$f" ]` guarding the literal
   unmatched glob under `set -euo pipefail`.
3. Prove the loop by EXECUTING a scratch fixture of simulated flat outputs
   before reporting done — parse gates and dry-runs catch neither a
   too-narrow glob nor the cleanup deleting unmatched files.
