---
name: snakemake-run-triage
description: Use when a Snakemake run failed; find the true root cause.
version: 1.8.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [snakemake, debugging, pipelines, hpc, omics, provenance]
    related_skills: [debugging, workflow-container-runtime, omics-script-engineering, proteomics-data-intake]
---

# Snakemake Run Triage

Given a failed Snakemake run, trace from the run log to the exact tool error,
determine whether the root cause is input data, tool/environment, or workflow
logic, and report which files are affected — with evidence, not a translation
of the error line.

## When to Use

- The user points at a `.snakemake/log/<timestamp>.snakemake.log` or asks why
  a pipeline stopped (`Exiting because a job execution failed`).
- A partial pipeline output tree needs triage before a rerun.
- A dry-run schedules jobs the user believes are up to date ("why does rule
  X rerun?", "how do I avoid re-running rules whose outputs exist?").

## Procedure

1. **Read the tail of the run log** and find the `Error in rule <rule>:` block.
   It names the jobid, input, output, and the rule's own log file(s). The run
   log almost never contains the tool's real error text — it is a routing
   slip. Also note the rule's generated wrapper script (e.g.
   `<outdir>/<sample>/<rule>_<ts>.sh`) — it is the exact command line to
   reproduce.
2. **Open the rule's declared log file(s).** The tool's real error is there.
   Quote the actual error line, not the Snakemake wrapper message.
3. **Reproduce the failing command standalone** in the same environment the
   rule used (container: `apptainer exec --bind <data roots> <sif> <cmd>`;
   conda: the env the rule declares). Reproduce FIRST with the environment
   the job actually had (env vars included) — the failure must come back
   before any cleanup — then repeat under `--cleanenv` as a bisect: success
   only under `--cleanenv` proves a leaked env var (half-initialized conda
   state, a host-only TMPDIR) is the cause. Starting with `--cleanenv` can
   mask exactly that class by making the leak disappear while the real run
   keeps dying. For containerized tools, first confirm the input is visible
   INSIDE the container (`test -e <path>`) before believing any "cannot open
   input" message.
4. **Classify the cause:**
   - *Tool/env*: the same command fails on a known-good sibling input too.
   - *Input data*: siblings parse fine, this one does not → validate the file
     (see `references/scientific-file-integrity.md` for mass-spec formats).
   - *Workflow logic*: the generated command itself is wrong → fix the rule.
   - *Config data missing*: a required reference/config key is null — the
     error names the key to fill (see "When the DAG never builds").
5. **Scope the damage.** Batch-test ALL sibling inputs of that rule with the
   tool's cheapest mode (metadata-only, dry-run, `--help`-level parse) so the
   report names every file that will fail on rerun, not just the first one.
   Cheapest mode does NOT reproduce temp-file-at-startup or spill failures:
   `--help` exits clean while a real run panics creating its temp file, and
   sort spills only past its buffer. Scope that class with a tiny REAL run
   per tool (slice a few thousand reads out of a real input), and read
   small-input success as evidence about the tool's temp behavior only, not
   about spill at production size.
   One bad file among many usually means an interrupted transfer. Compare
   per-file record counts against input size (spectra in vs PSMs out), not
   just parse success: a 10x+ yield outlier on a normal-sized input is a
   silent per-file data/parameter problem that survives the rerun — report
   it as a separate open item, not as part of the failure.
6. **Report:** rule + jobid, the verbatim error from the rule log (short
   quote), the root cause, the full list of affected files, and the concrete
   fix (re-fetch data / edit rule / fix env). Distinguish "this run failed"
   from "this rerun will also fail" — in a multi-stage wrapper these can be
   DIFFERENT bugs (see step 7). Report only the currently open problem:
   layers already fixed earlier in the same debugging session are DONE, not
   findings — restating them alongside the open item reads as extra
   problems and confuses the reader. Answer the stage the user asked about
   BEFORE the root-cause narrative: when they ask "is step X correct",
   verify X directly (counts, sizes, a parser check) and lead with that
   verdict — do not pivot to the cause you are chasing. When they ask what
   an error means, deliver the explanation only: no fixes, no re-runs, no
       side investigations until they ask. Match the depth to the question: a
       "why is it built this way" question wants the one-paragraph design
       answer from the repo's own code and comments, not source archaeology of
       installed packages. Once a fix is verified and the user moves on, stop —
       trailing verification of adjacent layers reads as noise.
   When the question is answerable from a cheap direct artifact (the
   dry-run's `Reasons:` block, one `stat`, a single rule-log line), deliver
   that verdict BEFORE any deeper forensics — a long investigation behind a
   short answer reads as no answer at all.
7. **If you changed a rule, validate the fix before handing back.** Run the
   exact wrapper script the rule generates (or its command sequence verbatim)
   standalone on the smallest sibling inside the tool's environment,
   end-to-end through EVERY stage — the stage after the one that failed often
   hides a second bug that only appears once the first is fixed, and a fix
   verified on the failing stage alone still leaves the rerun dead. When the
   smallest sibling is still too big to replay, build the fixture by slicing
   an indexed region out of a real input (`samtools view -b big.bam
   contig:start-end`) so it keeps the real data's characteristics; never
   'make it small' by copying the whole input and trimming — the copy streams
   and writes every byte first. Cheap parse/DAG gate first: the repo's own
   `python3 run_module.py --test <module>` (config parse + dry-run, seconds;
   snakemake on PATH) and `python3 run.py --test <workflow>` (script-only
   receipt mode: real DAG with tools NOT executed, every rule's shell
   receipt lands in log/cmd — diff receipts across code versions to prove a
   param rewiring kept command semantics), then `snakemake --dry-run` with a single absolute target: the
   snakefile must parse (a broken edit surfaces there) and the DAG must
   schedule only the intended jobs. Apply rule edits yourself; hand the pipeline rerun to the
   user — they run it (an explicit user order to execute overrides this:
   launch with the workflow env's bin on PATH, backgrounded with completion
   tracking, and monitor the rule logs).

## When the DAG never builds

`InputFunctionException` / `WorkflowError` during `Building DAG of jobs`
means a config lookup failed before scheduling — there is no rule log and
no `Error in rule` block. The traceback's wrapped exception (e.g.
`ValueError: Missing reference file ... set 'genome.gtf' in the workflow
config JSON`) IS the root cause and names the exact config key to fill.
Treat it as *config data missing*: diff the keys the module's input
functions `_require()` against what the config sets AND what actually
exists on disk/upstream before touching any code.

A null config value declared as a PLAIN input (e.g.
`gtf = config.get("genome", {}).get("gtf")` with no guard) raises the
cryptic `Input and output files have to be specified as strings or lists
of strings` — Snakemake's type complaint about the None, naming neither
the rule nor the key. It fires even when the rule's outputs are all up
to date (input declarations are still evaluated for rerun triggers), so
a finished rule can kill the whole DAG. Route every config-derived input
through `_require(...)` inside an input function (it names the JSON key to
fill), never a bare `.get()` in the `input:` block.

`WorkflowError: Unable to obtain modification time of file <path> although
it existed before` during DAG build is a DANGLING SYMLINK, not a concurrent
delete: plain `ls` shows the link itself, but the mtime check stats THROUGH
it. Confirm with `find <output tree> -type l ! -exec test -e {} \; -print`
plus `readlink` on one — the wholesale cause is a renamed/moved raw-data
directory: every link under the old name dies at once while the targets sit
intact under the new one. Repair by rewriting targets tree-wide (`ln -sfn`
with the corrected path component, verifying the new target exists first)
and re-verify zero dangling links remain. The error DEADLOCKS the DAG — the
rule that would recreate the links is downstream of them and can never be
scheduled — so manual repair is the only path in, and a `--dry-run` rerun
rebuilds nothing. Budget the rerun cost before promising a no-op repair:
relinking updates the LINK's own mtime, and Snakemake takes
max(link mtime, target mtime) for symlink inputs
(`Mtime.local(follow_symlinks=True)`), so a repaired input registers as
"updated" and cascades a downstream rerun even though the target file's
mtime is unchanged.

## When a rule is alive but makes no progress

A rule whose log has been silent for hours is usually COMPUTE-BOUND, not
stuck — triage before killing:

1. `ps -o pid,ppid,etime,pcpu,cmd` on the rule's process subtree. ~100% CPU
   on one core = a slow algorithm still working; 0% CPU = genuinely stuck
   (I/O wait, deadlock, missing pipe partner). Only the second case
   justifies a kill; the first needs a rewrite or patience.
2. Read the script the rule runs and grep for nested per-base/per-record
   Python loops over the large input (scalar PWM scans, per-site window
   re-scans that re-walk the same records). Quantify: benchmark ONE
   representative unit (one region, one chromosome), multiply by the real
   input's unit count, and report the extrapolated wall-time in days —
   "at this speed it finishes in 4 days" is actionable, "it's slow" is not.
3. Rewrite the hot loop vectorized (numpy) or with a single streaming pass,
   then PROVE equivalence: run the OLD implementation on a small real-data
   subset to freeze reference outputs, and byte-diff every output file —
   exercising the multi-chunk and multiprocess code paths too. Full-scale
   old-vs-new comparison on multi-GB inputs is impossible; that is exactly
   what the fixture subset is for.
4. Give the rewritten script per-chunk progress logging (done/total,
   elapsed, rate, ETA) so "slow vs stuck" is answerable from the log alone
   next time.

## Target scoping and forced reruns

What the target/force flags actually do (verified snakemake 9.x behavior —
mixing them silently changes the run's scope):

- Positional targets + `--forcerun T...` = build only T and its upstream and
  stop at T. Prefer this translation over `--until T...` (same scope):
  `--until` deadlocks with `BUG: Out of jobs ready to be started` when its
  set contains both a rule and one of its dependents — `dag.finish()` never
  decrements the readiness counter of dependents of an until job — and
  `--dry-run --until` dies the same way. `--until` also REPLACES the target
  set (`dag.set_until_jobs`), silently dropping `--target-jobs` expansions
  in a mixed command.
- `--forcerun T` with NO positional targets = force T inside the full
  default-target DAG, and every downstream dependent re-runs automatically
  ("Input files updated by another job") as T rewrites its outputs. This IS
  force-and-cascade-downstream — no extra flag exists or is needed. A CLI
  builder exposing it as its own option (e.g. run.py's
  `--forcerun-downstream`) translates to an explicit `all` positional target
  plus `--forcerun T...`.
- `--target-jobs 'rule:wildcard=value' --force` forces ONLY the named
  wildcard instance(s); the `rule:wildcard=value` form is mandatory (a bare
  rule name crashes the target-jobs parser). It REPLACES the default target
  set — add an explicit `all` positional alongside it to keep the whole DAG
  in scope. A bare wildcarded rule name in `--forcerun` forces ALL of that
  rule's jobs.
- Positional targets must lead argv (see the `nargs='+'` pitfall below).

## When a dry-run schedules jobs the user expects to keep

The dry-run's `Reasons:` block and each job's `reason:` line already answer
"why does rule X rerun / how do I avoid re-running finished rules", together
with one `stat` of each named missing file — start there, not in metadata or
rule-log archaeology.

1. Split the job list by reason. `output files have to be generated` =
   genuinely missing outputs (confirm with `stat`) — these are the ROOTS.
   `input files updated by another job` = cascade: each such job consumes
   an output of a root or of another cascading job, so it MUST rerun under
   `--rerun-triggers mtime`. Report the cascade as consequences of the
   root(s), not as independent problems — one lost upstream file schedules
   its entire downstream cone.
2. Fix the ROOT, never the leaves. If the root's outputs provably existed
   before (the rule log ends in its completion line and `.snakemake/metadata`
   holds a non-incomplete record with an endtime) yet `stat` finds nothing,
   the files were LOST after the run — a bulk move/copy left them behind,
   and the surviving siblings share ONE identical mtime second that dates
   the bulk operation. Find and `mv` the originals into place: mv preserves
   mtime, so the entire cascade cancels at the next dry-run, while a `cp`
   stamps fresh mtimes and every consumer still reruns. Regenerate only
   what is truly unrecoverable.
3. When the root genuinely must regenerate, say so plainly: its downstream
   reruns are then unavoidable (the new output IS newer) and correct — the
   leaves' results depend on the root's content. Skipping the leaves would
   ship stale derived results.

## Pitfalls

- A test-harness `PASS` can be vacuous: unit runners that cannot resolve a
  unit's output expressions (unbound wildcards) may skip it with "no
  resolvable targets" and report PASS without ever parsing the snakefile —
  a broken edit survives a fully green suite. After PASS, confirm the
  harness actually built a DAG for each unit; for every silently skipped
  unit, drive snakemake directly (`--dry-run`/`--list-rules` with concrete
  targets) before trusting the green. The workflow-level `run.py --test`
  wipes its `<out>/test` tree at launch, so parallel test invocations need
  distinct `-o` dirs or they erase each other's receipts mid-run.
- `Killed` + exit 137 with no traceback is the kernel OOM-killer, not the
  tool: confirm in `dmesg -T` (`oom-kill ... task=python, anon-rss=NNNGB`;
  when dmesg is permission-denied, `/var/log/kern.log` is usually
  world-readable and carries the same lines),
  then check `ps aux --sort=-%mem` — the culprit is often STILL running and
  will take the whole box (and other users' processes) down again; kill it
  before probing — by PID or a bracketed regex (`pkill -f '[t]mpcopy'`),
  since a `pkill -f` pattern that appears verbatim in your own command line
  matches the invoking shell and terminates it. The rule log only ever shows
  the wrapper's exit code.
- Whole-file record loaders (a `read_bed` that builds one dataclass per row
  with per-block tuple lists) inflate a compressed BED 100-1000x in RAM and
  OOM on multi-GB omics tables. Fix pattern: require chromosome-grouped
  input (`sort -k1,1`), stream it per chromosome, and emit outputs in .fai
  order — that also satisfies bedGraphToBigWig's ordered-chromosome
  requirement without buffering. Declare `resources: mem_mb=` on the rule.
  Before reporting one rule fixed, grep the module's sibling scripts for
  the same loader: they read the same files and fail next.
- A dry-run over checkpoint-driven targets lists only the sentinels and the
  checkpoints their input functions reach before an unresolved
  checkpoints.get() call — not the module's real job list. The full DAG
  expands only after the checkpoints run (the run log shows 'Updating
  checkpoint dependencies'), and the dry run grows once the index outputs
  exist on disk. A short dry-run job list is not a wiring defect; judge
  wiring from the post-checkpoint expansion of a real (or script-only) run.
- A rule-level `resources: mem_mb=` is INERT on its own — it is only a
  label until the snakemake invocation carries a global budget
  (`--resources mem_mb=<machine total>`); without it two huge-mem jobs run
  concurrently and the box OOMs anyway. Wire the budget into the
  workflow's CLI builder (default from machine RAM) in the same change.
- When one job in a running DAG is OOM-killed, snakemake SIGTERMs every
  other running job and exits; their rule logs then show
  `died with <Signals.SIGTERM: 15>` — those logs are victims, not causes.
  Correlate all job-log error timestamps, then read the kernel OOM record
  (`oom-kill ... task=python`) to find the real culprit's RSS.
- Sweeping a per-chromosome-grouped stream against sorted anchors silently
  DROPS data if input within-chromosome start order is violated — add an
  explicit sortedness check that raises naming the offending file, and
  remember `sort` needs `LC_ALL=C` or chromosome names order as text
  (chr1 < chr10 < chr2), which breaks a chr1,chr2-order assumption.
  Verify the production files' sortedness once before trusting a rewrite,
  and prove rewrites byte-identical: run the old implementation on small
  fixtures to freeze reference outputs, then diff every output file.
- When optimizing a per-fiber merge/coverage primitive, fixtures where each
  file has independent fiber names PASS silently even when the rewrite
  wrongly merges per-record instead of per-fiber-NAME: the bug only bites
  when the same fiber appears in multiple inputs (msp+nuc concat for
  coverage). Always add a fixture where msp and nuc rows share fiber names
  with overlapping coordinates, and re-run the FULL fixture diff after
  every shared-primitive change — a 'harmless' fast path can regress one
  caller only. Two more collision shapes from the same family: (1) each
  input file's parser assigns fiber IDs in its OWN namespace — mapping each
  file through a separate id table and then comparing IDs numerically
  across files (np.isin) silently misclassifies whenever the counters
  collide (msp fiber #27 lands on m6a fiber #27, a different read);
  resolve every file through ONE shared id table before any cross-file id
  comparison. (2) merge per-fiber BEFORE building +1/-1 coverage difference
  arrays — raw per-block diff arrays double-count a fiber whose own
  intervals overlap.
- Chromosome-GROUPED is not start-SORTED: `sort -c -k1,1` on a multi-block
  BED only validates that lines within a block share the first key — records
  inside a chromosome can still have non-monotonic starts. Streaming sweeps
  built for chromosome-grouped input silently drop or error on these. Tools
  that emit in their own secondary order (e.g. `ft fire --extract` emits in
  BAM/fiber order; SURVIVOR merge output is chromosome-grouped but
  position-unsorted, and VEP custom-GTF mode aborts on it with "input file
  appears to be unsorted") pass the naive `-k1,1` check while violating
  start order;
  verify with `sort -c -k1,1 -k2,2n`, and fix at the PRODUCING rule (sort to
  a temp file, then publish) so every downstream consumer inherits the
  contract instead of re-failing one rule at a time.
- A `--- Logging error ---` block ending in `TypeError: not all arguments
  converted during string formatting` is a logging EMIT failure, not a
  program crash: an f-string message (placeholders already filled) was
  given extra positional args and logging's `msg % args` blew up; the run
  continued, and the intended warning text is reconstructible from the
  block's `Message:` + `Arguments:` lines. Fix by merging into one f-string
  (or switching to %-placeholders). Standing rule: an f-string log call
  takes ONE argument — grep workflow code for
  `logger.(info|warning|error)(` followed by an f-string AND a comma
  argument to catch the whole family.
- `Error in rule ... message: None ... (check log file(s))` is the NORMAL
  shape of a rule failure — snakemake prints the message slot empty by
  design (the printer reads a message field the error dict never sets); the
  rule log holds the error. But the EMPTY-rule-log variant is a different
  animal: worker death, not a tool error. That block comes from
  `job.log_error()` called without a message (exit summary or the
  executor's silent failure branch — `executors/local.py` swallows
  `(KeyboardInterrupt, BrokenProcessPool)` and prints nothing), so a rule
  log that is empty or holds only a truncated shell trace means the job's
  worker process was KILLED or interrupted, not that the tool failed.
  Classify by TIMELINE and SIBLINGS before blaming code: reconstruct the
  dead attempt's runtime from the run log alone (job-announcement
  timestamp vs the error block's timestamp line) — instant death =
  config/argument error, death at a long runtime's tail = external kill;
  several jobs dying within a minute while same-batch siblings finish,
  plus the IDENTICAL job succeeding on a `--restart-times` retry, jointly
  exonerate rule, config, and input data. Trace the kill source with
  `/var/log/kern.log` (world-readable even when `dmesg` is
  permission-denied), `journalctl --user` / `-u systemd-oomd`, and cgroup
  `memory.max`; NO kernel trace at all points to a plain userspace
  SIGKILL/interrupt (shared-server interference or a runtime race), not
  OOM. Never conclude from the run log alone.
- A rule wrapping an internal orchestrator (manta's pyFlow, toil, CWL
  runners, snakemake-in-snakemake) fills its rule log with thousands of
  scheduling lines before dying; the real error sits in the `[ERROR]` /
  `error code:` lines, which quote the failing sub-task's stderr ("Last N
  stderr lines from task"). Grep the rule log for `ERROR`/`error code`
  instead of reading linearly, and expect 2-3 retries of the same sub-task
  first — the opening WARNING and the closing ERROR are the same bug.
- A skip branch that `ln -s`es an input that is itself a temp output leaves a DANGGLING output symlink the moment snakemake deletes the temp. Blast surface is any size-based resources expression (`max(2*input.size_mb, ...)`) that stats it at SCHEDULING time, before the run block starts: `InputFunctionException ... seems to be a broken symlink`, rule log 0 bytes, `message: None`, deterministic across all retries — and the traceback lands ONLY in the orchestrator's captured stdout log (run.py --log), not the `.snakemake` run log. Fix at the producer: hard link (`ln -f src dst || cp --remove-destination src dst`; survives temp deletion at zero copy cost, downstream must only READ) or copy — never symlink another rule's temp. When one artifact of a skip receipt already needed copy-instead-of-link, sweep its SIBLINGS in the same receipt: the earlier fix may have patched only the artifact that had already exploded (a `.bai`) while the twin (the `.bam`) kept the bug under a comment asserting "target is not temp" — temp status is config-dependent (keep_intermediates), so no such comment is durable. Extending lifetime by declaring the temp as INPUT of consumers only protects the declared consumers; output self-containment is the durable fix. Replay the joined receipt commands in a sandbox before handing back: fresh hardlink surviving `rm` of the source (stat + read it — the exact op the resources expression does), stale dangling symlink at the destination being replaced (`ln -f`), and same-inode re-run idempotence.
- A rule log error that is a PYTHON exception from the run block itself
  (`Error during <rule> execution: 'Wildcards' object has no attribute
  '<key>'`, TypeError, NameError — the wrapper's `except` caught and
  re-raised it, and the job died within seconds) is workflow-logic
  breakage, not tool/env: classify it as a rule fix and skip the
  reproduce-in-container step. The wildcard shape means the run block
  (often only the receipt filename) names a wildcard the rule's outputs
  don't define; a shared module rule whose outputs used to be
  config-supplied carries this bug LATENT and fires it the first time a
  config change schedules it — the rule was always broken, not newly
  broken. A sibling variant of the same module (e.g. its per-genome
  flavor) usually shows the correct wildcard to use.
- A `json.load` crash at `Expecting value: line 1 column 1 (char 0)`
  against a file a run block GENERATED is a writer bug, not empty/corrupt
  data: the write block emitted non-JSON text (the bash wrapper boilerplate
  — shebang, `set -euo pipefail`, completion echo — pasted into a data
  writer). Read the generating write block; a generated file's first bytes
  must be the payload (write-side rule: omics-script-engineering). The
  same class also kills TSV consumers: a sample/group table whose header
  row is pushed down by boilerplate lines dies as `Group table must
  contain columns: ...`. When you find ONE instance, sweep the whole
  module tree for the family — script it: flag every
  `.write("#!/usr/bin/env bash` whose enclosing `with open(...)` target is
  NOT the receipt-script variable (data files, logs, lists fed to tools).
  Copy-pasted writer blocks travel in families; 6+ modules carried the
  same contamination and only the first to run surfaced it.
- A wrapper script that appends `echo done` (or any trailing line) after the
  tool command exits 0 even when the tool failed, so Snakemake reports only
  "Missing output files" and the log ends with a fake "completed" line.
  Completion text is not success: check the declared output exists and is
  non-empty, and treat the rule log as authoritative. When every stage
  logged DONE and the tool exited 0 yet the job still fails with "Missing
  output files", nothing WRITES the declared file (a report deliverable
  named at design time and never implemented) — grep the producer script
  for the output basename instead of hunting for a swallowed error.
  Also py_compile and grep for deleted variable names in any HAND-EDITED
  rule file before pushing: a `real_bam = os.path.realpath(...)` line
  removed while its `bam_dir = os.path.dirname(real_bam)` consumer
  survives dies as NameError inside a `try/except Exception: return
  False`, silently flipping the detection branch forever.
  Variant: the producer DOES write the outputs but under a NEAR-MISS name
  (a typo'd directory like `statstics` vs declared `statistics`) — Snakemake
  then DELETES the declared outputs it did find after failing the job, so
  the post-mortem dir lacks files the log proves were written seconds
  earlier; no mystery deleter. The undeclared near-miss twin survives the
  cleanup and is the fingerprint. Grep the producer script AND every
  mention in the snakefile (the `all` rule's expand can carry either
  spelling), fix all of them, `mv` the near-miss product to the declared
  name (mtime-preserving), and let the rerun regenerate only the deleted
  outputs. Common producer of this class: tools that name EVERY output
  artifact after the input file's basename (cnvkit batch names .cnr/.cns/
  plots after the BAM, suffix included) while rules register bare
  <sample>.ext — a relocation receipt that only `mv`s between directories
  preserves the mismatch forever; it must RENAME (strip the input suffix)
  during the move. Before writing such a receipt, ls the tool's PREVIOUS
  output dir on disk (evidence of the real naming), and replay the
  generated relocation segment in a sandbox against those real filenames —
  both the happy path (exact expected name set) and a negative path (staged
  files missing -> receipt must exit non-zero, else it echoes success over
  a silent near-miss again). Add an explicit `[ -s <declared> ] || exit 1`
  guard in the receipt after relocation so this class fails loudly in the
  rule log instead of as a cause-less "Missing output files". With a run.py-style orchestrator wrapping snakemake, the
  `Missing files after N seconds ... (parent dir contents: ...)` listing
  that exposes the twin sits in the ORCHESTRATOR's captured stdout log,
  not the `.snakemake` run log — grep both.
- Snakemake MANGLES wildcard values that contain quote characters: a
  leading single quote is eaten ('x'_y parses back as x'_y), so the declared
  outputs (built from the target string) and the files the run block writes
  (built from wildcards) diverge and the job dies MissingOutputException with
  "parent dir not present" while a ONE-CHARACTER-different name sits in the
  parent listing. Fingerprint: expected vs on-disk names differ only in a
  quote. Rule: never let derived name tokens carry `'` or `"` — sanitize at
  the token generator (every copy of the tokenizer; they multiply), with the
  resolver's comparison form updated identically so token↔name round trips
  stay exact. When wildcard semantics are in doubt, a ONE-RULE snakemake
  repro (output pattern + a run block printing `wildcards.s`) settles it in
  one minute instead of theorizing over error listings.
- When the user rejects a stale-artifact explanation ("I deleted the tree"),
  re-check the premise against the filesystem (file mtimes across the WHOLE
  tree, not one file) AND the generator's output CONTENT: a code bug that
  writes wrong content reproduces on a perfectly fresh tree, so "fresh
  artifacts" never exonerates the generator. Lead with content evidence
  (e.g. an artifact whose internal counts contradict its own source table),
  not with the artifact's age.
- The job that errored first in the run log is scheduling order, not
  causality — other jobs' inputs may be equally broken and just never
  started. Batch-check siblings (step 5) before claiming scope.
- When the host has the file but a containerized tool says it does not, the
  path is usually invisible inside the container (missing `--bind`), not
  wrong. Verify visibility in-container first; see workflow-container-runtime.
- A rule whose skip-branch symlinks its input as its output must link the
  STAGING-layer input path, never `$(realpath <input>)` — resolving through
  to raw data pins rule outputs to external raw-data paths that dangle en
  masse when the data dir is renamed; only the staging layer (cheaply
  rebuilt by the meta step) should carry that coupling. But keep realpath
  where the container needs it: tools follow the staging link INSIDE the
  container, so the `--bind` list must cover the real target's directory —
  and a bare `except Exception: return False` around such helpers turns the
  NameError from a half-finished edit into permanently-wrong silent
  behavior. py_compile and grep for a deleted variable's name before
  pushing any hand-edited rule file.
- A rule log showing temp-file creation death — Rust `Unable to make a temp
  file: ... PathError`, GNU sort `cannot create temporary file in '<host
  path>'`, abort/exit 134 with no tool output — is a TMPDIR leak, not data
  corruption: the job inherited a host-only TMPDIR the container cannot
  write, and the error names that host path. Confirm with
  `echo $TMPDIR; test -w "$TMPDIR"` inside the rule's container. Root
  mechanism and fix live in workflow-container-runtime.
- A rule log whose ONLY content is the wrapper's
  `apptainer exec ... returned non-zero exit status 255` — no `set -x`
  trace, no tool output — means the container never STARTED (unresolvable
  image path or a nonexistent `--bind` source), not that the tool failed. Reproduce the apptainer command
  verbatim to surface `could not open image`, and check the sif path the
  rule actually resolved (stem-based fallbacks can point at a directory
  that does not exist) before reading anything into the exit code. The
  concrete resolution chain in config-driven harnesses: an explicit
  `env.<Module>` mapping in the workflow config TEMPLATE wins; with no
  mapping the fallback path is usually nonexistent. A module newly wired
  into a workflow must register its image in EVERY config template whose
  workflow runs it — registering it only in the template that was tested
  leaves the sibling workflows dying at container start, and dry-run never
  notices (no containers on dry-run). Fix the TEMPLATE, regenerate the
  materialized config (raw.json keeps the stale mapping until the launcher
  rewrites it), then verify with a scoped single-rule run (`snakemake -s
  <wf>.smk --configfile <raw.json> <one output>` with the run's own --sdm /
  --singularity-args) — it completes the failed job in place, so the user's
  rerun just continues the DAG. When
  EVERY containerized job of a manual relaunch dies this way within seconds
  while non-container jobs survive, verify each `--bind` source exists
  (`mkdir -p` the stale one) before image archaeology — a replayed command's
  recorded tmpdir bind is the usual cause.
- Rule log ends in the wrapper's own success echo yet the job dies
  `message: None` on EVERY attempt: check the declared outputs for a
  SYMLINK whose target is gone (`readlink` + `ls` on each output) before
  any retry-semantics archaeology — a skip branch that `ln -s`s an input
  which is a TEMP output of an upstream rule (e.g. a STAR `.bai` no rule
  declares as input, so snakemake deletes it the moment its producer
  finishes) yields a dangling symlink; snakemake's post-run check follows
  symlinks and raises MissingOutputException ("missing locally, parent dir
  contents:" lists the very name that dangles — that listing is the
  fingerprint). Deterministic across all --restart-times retries: the
  success echo just proves the script ran, not that outputs are valid.
  Fix: declare the temp file as INPUT of the consuming rule (keeps it
  alive until the job runs) AND copy it into the output instead of
  symlinking (the temp dies once this consumer finishes, so a symlink
  would dangle for the NEXT consumer). One `ls`/`readlink` settles this
  class; do not spend repros on snakemake retry/cleanup internals unless
  the fix depends on them.
- Snakemake aborts the DAG build at the FIRST failing input function, so
  the other missing config keys stay invisible and a fix-one/rerun loop
  surfaces them one dry-run at a time. Enumerate them first: grep the
  module tree for `_require(` / the erroring key lookups, or rerun
  `--dry-run` with the failing blocks disabled via config `enabled` flags.
- `dd` reading the whole file cleanly proves the disk is fine, not the file:
  corruption baked in at copy time reads back perfectly. Integrity of binary
  scientific formats needs structure checks or a parser, not I/O success.
- Report language must not implicate verified-good upstream stages. "Zero
  hits / empty output" phrasing reads as "the data is bad" unless the cause
  is attached in the same sentence. Open the report with an explicit
  "verified NOT the problem" list (e.g. raw2mzml OK: N files, spectra counts,
  no truncation) before the root cause, and keep every symptom statement
  tied to its cause ("zero hits BECAUSE the DB was nucleic-acid FASTA").
- A rule log filled with tool usage/help text is an ARGUMENT error: the
  complaint line (e.g. Unknown option(s) ...) sits at the TOP of the log
  and the usage dump buries it — read the head, not just the tail. Diff the
  rule's flags against --help/--helphelp run INSIDE the rule's container;
  CLI flag names drift across major tool versions and stale names often
  survive in config keys (e.g. -train_FDR vs -trainFDR).
- GATK wraps TWO CLI parsers with incompatible temp-dir spellings: Picard-
  style tools (AddOrReplaceReadGroups, MarkDuplicates, CreateSequenceDictionary,
  BedToIntervalList, CollectHsMetrics) accept only `--TMP_DIR`, GATK-native
  tools (Mutect2, HaplotypeCaller, SplitNCigarReads, VariantFiltration,
  BaseRecalibrator, GenomicsDBImport/GenotypeGVCFs) accept `--tmp-dir`.
  Wrong spelling fails instantly with `<flag> is not a recognized option`.
  When one module has plain + polygenomes twin copies, fix BOTH: the tmp-
  namespacing change landed with `--TMP_DIR` in one twin and `--tmp-dir` in
  the other, so the broken twin only dies when its chain first runs.
- Agent-side background execution is memory-capped: `terminal(background=true)`
  jobs run in a `hermes-worker-*.scope` cgroup (~4 GB observed) and a big
  java (-Xmx30g, e.g. MarkDuplicates) is cgroup-OOM-killed mid-run; the rule
  log shows `died with <Signals.SIGTERM: 15>` and only journalctl names the
  scope (`oom_memcg=...hermes-worker-...scope, task=java`). Not a pipeline
  bug and NOT reproducible in the user's own `nohup` run. Verify heavy jobs
  outside that scope: `systemd-run --user --unit=<name> --collect -p
  MemoryMax=64G /bin/bash -c '<snakemake ...>'` from a foreground call.
- A downstream tool aborting on no-decoys / no-matches / discrimination-
  impossible is usually a cascade from a structurally EMPTY upstream
  output (zero hits, file exists). Count records in the intermediate and
  read the upstream tool's log for no-hits-inside warnings before touching
  the downstream rule's parameters.
- A wrong reference fails SILENTLY or as contig chaos depending on the
  rule type — validate the reference against the analysis before a batch
  run. Wrong TYPE (a genome DNA FASTA fed to a peptide search engine):
  zero identifications after hours of compute (alphabet heuristic: protein
  sequence is not a subset of ACGTN); nothing in a decoy/search-DB chain
  translates DNA to protein: decoy generators only shuffle or reverse
  their input, and the genome-derived proteome is the annotation's protein
  FASTA (e.g. GENCODE pep.all / UniProt) supplied ready-made. Wrong
  SPECIES/ASSEMBLY of the right type splits per rule: reference-lookup
  rules panic on a missing chromosome, overlap rules report zero anchors
  passing threshold, sortedness validators complain a chromosome is
  "outside the .fai order", and join-only rules "succeed" with every
  annotation column empty. When several rules fail this way at once, check
  the resolved reference (the materialized config's genome.default and its
  references block) against the project species BEFORE debugging any rule
  — a launcher argument or template regeneration re-points a whole DAG at
  another project's genome. Outputs a wrong-reference run "produced
  successfully" by joining nothing are INVALID: delete them before
  rerunning, or mtime triggers skip the rule and ship the garbage.
- A staging file named `<output>.tmp` breaks tools that infer file format
  from the file extension: the tool aborts with "Could not determine ... file
  type!" before reading any data. Keep the true format suffix in staged
  names (`x.sanitized.pepXML`), or pass the tool's explicit type flag — and
  verify via `--help` inside the container that the flag exists in THIS
  version: tools may offer type override for output but not input (e.g. OpenMS
  IDFileConverter has `-out_type` and no `-in_type`), in which case the staged
  input must carry a real suffix.
- Options with `nargs='+'` (`--rerun-triggers mtime ...`, `--sdm apptainer
  ...`) swallow following positionals: a target path placed after one is consumed as another value
  and the run dies with an invalid-choice error that NAMES the target. Use
  the `--opt=value` form, or put targets before such options. For a
  choices-constrained `nargs='+'` option, comma-joined values are ONE
  token to argparse and die with `invalid choice: 'code,input,...'` — the
  `=` form does not rescue them; list the values SPACE-separated
  (`--rerun-triggers code input mtime params software-env`).
- Replaying the `Command:` line recorded in a run log is LOSSY: the log
  space-joins argv, so a single token that CONTAINS a space (e.g.
  `--singularity-args '--bind ...'` — argparse accepts a value token with a
  space in it as a value, not an option) comes back as two tokens and the
  replay dies `expected one argument`. Rebuild such values as ONE shell
  word before eval; and re-verify every `--bind` source still exists — the
  recorded command pins the ORIGINAL launch's tmpdir (also baked into the
  materialized config's tool `tmp-dir` keys), which /tmp cleanup may have
  removed since.
- Switching `--rerun-triggers mtime` to provenance triggers (`input`,
  `code`, `params`, `software-env`) to shrink a rerun list backfires: those
  triggers require metadata for every job, so missing-metadata jobs and
  changed input SETS get pulled INTO the run (job count goes up, not down).
  The dry-run note "N jobs have missing provenance/metadata" is
  informational under mtime-only triggers and safe to ignore there. Shrink
  a rerun list by repairing the root (missing/lost output), not by changing
  triggers.
- A foreground run killed by an agent-side timeout (not the pipeline's
  own failure) leaves the in-flight output marked INCOMPLETE in
  `.snakemake` metadata; the next plain rerun lists it under
  `Incomplete files:` and refuses to rebuild. Rerun the SAME command with
  `--rerun-incomplete` to collect just that job — do not delete the
  half-written output and force a full regeneration.
- When validating an engine rewrite against a LIVE pipeline output, prefer
  byte-diffing against the PRE-change artifact over re-deriving expected
  values — but if the artifact was produced by the buggy version, freeze
  expectations from a small fixture first and treat the big diff as the
  bug's fingerprint, not the reference.
- `IsADirectoryError: [Errno 21] Is a directory: '/'` from an engine
  receiving a path argument means the rule passed `input.<name>[0]` on a
  conditional input declared as a BARE STRING (`x = <str> if cond else []`)
  — indexing a Namedlist entry that holds a string indexes the STRING
  (first character `/` of an absolute path). Normalize conditional inputs
  to lists (`[<str>] if cond else []`) so `[0]` is element access.
- A run-block dying within seconds with
  `'Params' object has no attribute '<name>'` after a params-block rework
  is a dropped declaration, not a snakemake quirk: grep the run block for
  every `params.<name>` reference and add each missing key to `params:` —
  dry-run never executes run blocks, so only a real run (or replaying the
  generated wrapper) catches it.
- After changing an output DECLARATION's shape (single file replaced by a
  done-marker + figure subdir), sweep the LIVE materialized config's
  outfiles list for stale paths — a leftover old-shape entry kills the
  next run at `rule all` with `Missing input files` naming paths no rule
  produces anymore, even though every rule and the DAG are correct.
- `--default-resources tmpdir=<dir>` used to retarget only the temp dir can
  silently activate the flag's OTHER default presets (mem/disk sized from
  input), changing job accounting and scheduling — check the installed
  snakemake's default set before using the flag for one resource. Setting
  the spawned process's TMPDIR instead moves only the temp dir: snakemake's
  default tmpdir resource follows $TMPDIR and is mirrored into
  TMPDIR/TEMP/TEMPDIR for every shell job.
- A target must match the rule's output STRING: a relative target against
  an absolute `output:` pattern raises MissingRuleException for a rule that
  exists in `--list-rules`. Changing into the output directory does not
  help — pass the same (usually absolute) path the rule declares. A bare
  WILDCARDED rule name as a positional target dies `Target rules may not
  contain wildcards` before the DAG builds; `--target-jobs` cannot replace
  it (bare name crashes `parse_target_jobs_cli_args`, `rule:` fails
  "Given wildcards ... do not match output file"). The generic translation
  for "run all jobs of this rule": a forced dry-run probe
  (`--until R --forcerun R`, single rule — multi-rule until sets deadlock
  on #823) enumerates the rule's jobs and their `wildcards:` lines, which
  become `rule:wildcard=value` `--target-jobs ... --force` specs.
- Editing a rule (its `output:`, `params:`, or just the run-block commands)
  does NOT rerun its existing outputs under `--rerun-triggers mtime`:
  Snakemake answers "Nothing to be done" (or silently skips the rule) and
  downstream jobs consume pre-fix products, replaying the old failure. After
  such edits, run the rule with `--forcerun <rule>` — or, more robustly,
  DELETE the rule's stale outputs (upstream products stay, so rebuild is
  cheap conversion). When the user reruns and reports the SAME error the fix
  was supposed to solve, check the failing rule's input timestamps against
  the fix time FIRST: timestamps older than the fix mean stale products, not
  a broken fix. Same shape for container fixes: a repaired sif sitting in
  scratch proves nothing until it is deployed to the path the rule resolves
  — md5 the DEPLOYED artifact against the fixed build (and check its mtime)
  before concluding the fix failed. The rule log's apptainer invocation names
  the exact sif path the job actually used.
- `MissingInputException for rule all` listing plausible-looking output
  paths, while the rules exist in `--list-rules`, is a CONFIG-SHAPE
  mismatch: the rules read config keys that no longer exist (e.g. a nested
  config was flattened or half-migrated) and silently fall back to default
  path templates — the "missing" inputs are the rules' DEFAULT outputs,
  which is why the paths look wrong-but-familiar. Diff the keys the rules
  READ against what the repo's `run<Workflow>()` registration WRITES and
  the log's per-rule output paths against the config's outdir; do not start
  hunting for missing files.
- Each job executes as a subprocess that re-parses the snakefile, so a rule
  fixed while the run is still active is picked up by jobs that have not
  started yet; already-failed jobs stay failed (retries 0) and one rerun of
  the same top-level command afterwards collects just them (mtime triggers
  skip completed outputs). Do not kill a healthy long run to apply a rule
  fix. The same reach applies to config-SHAPE changes (e.g. flattening a
  key into a discriminant object): jobs re-read raw.json from disk, so
  removing the legacy parse branch requires migrating the LIVE raw.json
  to the new shape in place — miss it and every not-yet-started job dies
  at parse time the moment the running one finishes. A run log may therefore show errors the CURRENT tree can no longer
  produce: diff the error timestamps against the suspected fix's commit/file
  mtime before concluding the fix is broken — errors older than the fix mean
  the run predates it, and a rerun just collects the failed jobs.
- Snakemake re-prints every `Error in rule` block in its exit summary —
  one failed job appears TWICE (failure time + exit echo). Dedupe by
  (rule, jobid) and check each block's timestamp line before counting
  failures: a "new" error at exit time is usually the summary echo of an
  old one, not a second bug.
- Launching a second snakemake against the same workdir while a run is
  still ALIVE dies at once with IncompleteFilesException — the live run's
  in-progress outputs are marked incomplete in `.snakemake` metadata.
  An `IncompleteFilesException` dry-run after a "failed" run can list
  outputs of jobs that are STILL RUNNING: when one job errors, the main
  snakemake stays alive waiting for in-flight siblings (the run log ends at
  the error block with no "Shutting down" yet). Check `ps` for the live main
  snakemake BEFORE deleting "incomplete" outputs — deleting them while the
  writer still runs wastes its compute and races it; kill the doomed job
  subtree first (the error already guarantees its outputs will be rejected)
  and let the run exit cleanly. Corollary: mtime NEWER than the run's error
  timestamp on an "incomplete" file is the fingerprint of a still-writing
  job, not a finished orphan.
  Check `ps` for a live snakemake/run.py before relaunching; once it
  exits, the SAME command is the correct rerun (finished outputs skip,
  failed jobs retry). A KILLED run (SIGTERM/SIGKILL of the main snakemake)
  can leave stale `.snakemake/locks/` entries (`0.input.lock`/
  `0.output.lock`); every later run then dies at `LockException` before
  scheduling anything. After confirming no live snakemake, clear the lock
  dir before relaunching.
- Snakemake rejects functions in `output:` (`Only input files can be
  specified as functions` — functions are input-only). Express conditional
  outputs as dict expansion: `**({"mztab": path} if config.get("expdesign", "") else {})`.
- A run-block that opens its own log with `"w"` (the setup_logger pattern)
  truncates the log at every attempt: by the time you read it after a
  failure, the PREVIOUS attempt's evidence is gone. When iterating on a
  failing rule, copy the rule log aside before each rerun. Inside a live
  run with `--restart-times N` the truncation race is SECONDS wide — the
  next attempt's run block opens the log before any manual copy — so
  automate the capture: a background watcher that snapshots every rule log
  matching `ERROR|failed|Killed|Traceback` into a side dir on a ~10s poll
  (bounded loop; per-attempt timestamped copies). Deterministic failures
  re-leave their trace on every attempt (only the FINAL attempt's trace
  survives, with no successor to truncate it) — never declare the error
  evidence unrecoverable while retries are still scheduled; arrange to
  catch it instead.
- Snakemake removes a rule's `directory(...)` output ENTIRELY before the
  rule runs — any OTHER rule (or manual step) that wrote into that directory
  has its files silently deleted with no error, and the deleting rule's log
  shows only its own success. Never point two producers at one directory
  output: give the second producer its own sibling directory, and when
  auditing a result dir that is "missing" files, compare file/dir mtimes
  against BOTH rules' log start times to find the wipe.
- A rule wrapper that catches an exception, logs `error`, and continues
  makes the job report success with missing deliverables — the log's error
  lines are the ONLY trace. Grep rule logs for `ERROR|Error|Traceback` after
  any "suspiciously incomplete" run, and when hardening a wrapper, let the
  exception propagate instead of swallowing it.
- Never probe by writing files into the pipeline's real output paths: a
  manually written header-only test file satisfies mtime triggers and the
  next run reports "Nothing to be done" on a garbage deliverable. Probe in
  a sandbox directory; before trusting "Nothing to be done", check the
  target's size/content, not just its existence. Same poison delivered by
  a SCRIPT's own zero-input guard (it "succeeds" writing header-only
  placeholder outputs when its input counted zero): attribute which writer
  produced a header-only file by stringing the tool binary (`strings
  $(which tool) | grep '^#'`) against the wrapper script's placeholder
  constants — tool format and guard format are different literals — and
  make every aggregator hard-fail on a per-sample result of 0 rows, since
  the silent drop surfaces many rules later as a missing-group error.
- `snakemake --touch` runs (often used to mass-update outputs after a data
  migration) overwrite every output's mtime and DESTROY the write-time
  evidence: a touched file's content can be arbitrarily older than its
  mtime. Provenance after a touch launders the tree via `stat` BIRTH
  times, the rule's generated receipt scripts in the output/log dirs, and
  the rule log's own mtime (a real run rewrites all three; a touch updates
  none of them), and read multiple `.snakemake/log/*.snakemake.log` files
  for `--touch` in their Command lines — plus the orchestrator's own log
  (run.py records the full snakemake argv in its `--log` file) — before
  trusting any mtime ordering. A touch also rewrites the job record's
  `endtime` in `.snakemake/metadata` to the touch moment, so metadata
  endtime is no more trustworthy than mtime after a touch.
- Config values the schema declares nullable (`"type": "null",
  "nullable": true`) mean UNSET, but `dict.get(key, default)` returns the
  explicit None and a `" ".join(cmd)` around the CLI list dies with
  `sequence item N: expected str instance, NoneType found` (N locates the
  arg). Treat null as unset for every CLI-bound config value
  (`params.get(k) or default`, explicit `is None` check for numbers) and
  str()-join defensively; check BOTH the template JSON and the
  materialized run config for the null.
- When a rule embeds `python3 -c '<code>' <fixed args> <variable args>` in
  its generated wrapper, the argv contract is invisible at the call site and
  misalignment shows up as garbage VALUES in output columns (a path inside a
  channel field), never as an error. Bind positions explicitly at the top of
  the embedded code, put fixed args (out path, flag values) before
  variable-length positionals, and self-check inside the code (exit naming
  the offending argument if a "directory" is not a directory). `--dry-run`
  never executes the run block, so only replaying the generated wrapper
  catches this class.
- Changing deliverable paths touches every consumer of the path SHAPE,
  not just two files: the rule's `output:` pattern, the subworkflow's
  module-config wiring (outdir keys), any downstream scanner or glob that
  hardcodes the old path's component count (a discovery checkpoint glob
  parsing `len(rel) == 8` breaks silently when a rename drops a path
  component — it just finds zero units), the scripts/report code that
  globs result filenames (a renamed prefix strands the report's image
  embed), the `node.py` outfiles registration, AND the already-materialized
  config JSON — raw.json on disk does not refresh from node.py on rerun, so
  rule `all` keeps demanding the old paths with MissingInputException even
  after the code is correct. Grep the whole repo for the old path fragment
  and the old filename prefix before landing the rename. When the
  producing code did NOT change, `mv` existing complete outputs to the new
  paths instead of rerunning (mv preserves mtimes, so mtime triggers accept
  them and only genuinely missing deliverables run); DELETE, do not move,
  outputs whose producing code changed — the old products are stale by
  definition. Stronger shape: when the run CLI REGENERATES the materialized
  config from a template (e.g. `config/<Workflow>.json`) on every
  invocation, edits made only to the materialized JSON are silently
  reverted by the next run — land the fix in the TEMPLATE and any
  generator auto-fill as well. Check the template for stale
  Check the template for stale foreign-project defaults (species/assembly/
  genome from another organism, a column_order/exclude list naming ANOTHER
  dataset's groups — usually cosmetic since engines ignore unknown names,
  but it silently disables the intended ordering) whenever the run config
  shows values the user never set: every regeneration re-injects them.
- A commit that renames a consumed file to match the producer's real naming
  fixes MissingInputException but not the COLUMN contract: the file the
  producer actually emits may be an earlier pipeline stage than the one the
  consumer reads for (uncalled vs called CNVkit `.cns` — log2 only vs
  integer `cn`). After any input-rename fix, diff the found file's header
  against every column the consumer reads before rerunning.
- A standalone probe where you hand-type the corrected tool command
  validates the FLAGS, not the code that builds them. After wiring new
  flags into a script or rule, replay once through the CODE path (the
  script's own CLI, or the rule's generated wrapper): an edited command
  builder is a fresh source of drift, e.g. a leftover `--offline` in the
  code survives a fix that was only ever verified by hand.
- A populated-but-worthless output (records present, but every score or
  q-value sits at the floor of chance) is a NO-SIGNAL analysis, not a
  scoring-tool bug: when a learner-based rescoring step estimates zero
  positives at q<0.01, the cause is upstream parameterization. Check that
  the search's modification settings match the sample chemistry first —
  labelled samples (TMT/iTRAQ/SILAC) need the label as a FIXED modification
  (e.g. TMTpro on K and N-term), or real analytes mass-mismatch and only
  unlabelled contaminants match. After each fix, count the records passing
  the intended threshold and compare against the unfixed run before moving
  on. Proteomics/OpenMS specifics:
  `references/proteomics-openms-triage.md`.
- A statistical-test rule that computed normally for hours and then died
  with `All features were skipped; nothing tested` (or "succeeded" into an
  all-NA merged matrix) is a DESIGN-shape failure — the rerun CANNOT fix
  it, so say so instead of hunting a tool/data bug. Diagnose with two
  cheap counts on the rule's long-table input: rows per (feature, group)
  — a per-sample aggregate gives n=1 per group while per-feature tests
  need >=2 — and feature-ID overlap across samples (an axis built from
  per-sample peak coordinates can share almost nothing between samples;
  count it, do not assume). Fix is upstream design: a shared feature
  axis (fixed region BED for every sample, or family-level collapse such
  as TE subfamily) or dropping the contrast to descriptive comparison.
  VALID design with n=1 per group: make each LOCUS a data point — the
  long table carries one row per covered locus x sample with ALL
  annotation levels as columns (subfamily/family/class), the family/
  subfamily being the feature column sigtest's -f selects, so one sweep
  serves every level and a group's n is its covered-locus count
  (thousands). sigtest's sample-mode (auto/MW) accepts many rows per
  (feature, group); only COUNT mode (chi2/fisher) forbids duplicates.
  Before shipping, scale-check the plot: a single all-in bar figure
  breaks matplotlib's 2^16-px canvas past ~380 features at 300 dpi
  (`ValueError: Image size of ... pixels is too large`) — plot ONE
  FIGURE PER FEATURE in that regime (bounded canvas; ~400 ms/figure
  serial, shard across processes with a module-level render function
  for pickling), gate any all-in overview behind a feature-count
  threshold, and when a rule exposes `threads`, wire it through to the
  renderer (an unwired `--threads` flag leaves a 1271-figure set
  single-threaded at ~8 min where 6 workers do ~30 s). A figure
  SUBDIRECTORY of per-feature plots is tracked by a done-marker file
  in `output:` (never `directory()`), written by the engine after the
  last figure. When the tested level is a config knob, it
  lives in the CONSUMER's Params block (sigtest), and the contrast
  namespace can carry it as a suffix (`<contrast>.<level>`) so results
  for multiple levels coexist instead of overwriting each other.
- Auto-derived per-reference config resources (a `genome.fai` inferred next
  to the FASTA, a sorted+tabixed GTF sibling, a species TE library) must be
  wired into BOTH the workflow's config-fill code AND its template JSON:
  the template's explicit entries win, and a null template entry blocks the
  auto-fill only when the filler checks it — audit both sides when a
  reference works for one workflow but its sibling workflow (sharing the
  module) misses the resource. A null optional key does more than miss a
  resource: it DISCONNECTS the generating rule from the DAG — a
  `genome_index` rule whose output is `<fasta>.fai` is dead code while no
  config key demands that path, because the consuming rule declares the
  input only when the key is set (dry-run it: the index rule must appear in
  the DAG when the fill is correct). Auto-fill null derived indexes
  (`fai = <fasta>.fai`) in the config builder, sweep template AND
  materialized config for indexes already on disk (`.fai`, `.mmi`, sorted
  bgzipped GTF) and fill them rather than scheduling regeneration, and make
  the consuming SCRIPT skip-with-warning when an optional input is absent —
  a None passed into a parser (`pd.read_csv(None)` → `ValueError: Invalid
  file path or buffer object type: <class 'NoneType'>`) crashes a job that
  had everything it needed to degrade gracefully.
- A `ModuleNotFoundError: No module named 'X'` raised at `pickle.load` inside
  a container is a CLASS-DEFINING module problem, not a missing dependency to
  install: the pickle references module X (the tool that BUILT it), and
  unpickling requires X importable in the READING environment. The file is
  environment-coupled forever. Typical shape: a downstream plotting rule
  unpickles an upstream tool's index file (e.g. TElocal's `.locInd`) in a
  figure container that never had the tool installed — worked never, fails
  first run. Fix without rebuilding containers: materialize the pickle into a
  portable format ONCE, in the container that CAN read it (the tool's own
  env), by re-implementing the tool's traversal (mirror the reading script's
  loader exactly), dump TSV there (tool envs often lack parquet engines),
  convert TSV→parquet in the plotting container, and drop it next to the
  pickle under the cache name the reading script already checks
  (`<pickle>.parquet`) — many loaders already prefer such a cache. Verify the
  cache row count equals the traversal count, then replay the rule's wrapper.
  If sibling scripts import the pickle-walking loader DIRECTLY (bypassing
  the cache check), repoint them at the cache-aware entry point — one delegation
  edit usually covers a whole family via their shared imports.
- A batch of per-feature render workers (multiprocessing.Pool) dying with
  the TEST's ValueError (`Each group must have at least 2 data points`)
  means the renderer RE-RAN the statistical test on rows the test stage
  had already skipped — one bad feature kills the whole pool. Statistics
  flow ONE WAY: test once into the results table; renderers consume table
  rows (skipping test='skipped') and reconstruct derived display keys
  with the house thresholds. When a renderer needs stats the table lacks
  (e.g. effect_size_interpretation), derive it from stored values —
  never re-test.
- An unpinned container env spec — a yaml with bare `pertpy`/`numpyro`/`jax`, or a bioconda tool whose own package pins nothing (manta depends on bare `libboost`) — floats every rebuild to latest versions, and the image can be BORN broken: the solve installs lib X.Y while the tool's binaries link soname X.Z, so the FIRST real run dies inside the container with `error while loading shared libraries: lib*.so.X.Z` (exit 127, container started fine — no "worked before" ever existed, and the yaml looks innocent). Diagnose in-container: `ldd <binary> | grep "not found"` vs the versions recorded in `conda-meta/`; repair rootlessly and pin the lib in the source yaml (workflow-container-runtime, `references/sif-library-repair.md`). When a rule DID work before and fails on unchanged inputs, diff the sif/def mtimes and the container's package versions against the last success FIRST — the workflow code is innocent; fix Python-API drift in the workflow's own script (normalize/validate data before calling the library), not by version archaeology of a lost old env.
- pertpy scCODA + anndata>=0.12: `obsm` coerces 1-D entries into (N,1) columns, so `prepare()`'s `sample_counts` (= `np.sum(X,1)`, meant to be (N,)) is stored and passed on as (N,1) — a later `reshape(-1)` assignment is coerced back silently. numpyro's DirichletMultinomial broadcasts (N,1) totals into an (N,N) batch whose multinomial support check marks every obs row out-of-support -> `log_prob = where(mask, lp, -inf)` -> "Cannot find valid initial parameters" (and "invalid total_count parameter" when prepare's 0.5 zero-pseudocount made totals fractional). Verify array-shape fixes by READ-BACK after assignment, not by the assignment succeeding; when a store coerces, fix at the consumer boundary (wrap the model, flatten n_total there) and integer-pre-fill zeros. Same class: a sampler that cannot find valid initial parameters on CLEAN integer counts is often a shape/broadcast problem silently invalidating the likelihood, not bad data. Decisive check for "worked before" env regressions: run the library's OWN doctest example (pertpy's Haber scCODA example) in the suspect container — it failing proves the env combo, not your data. And the `log2-fold change` column of `get_effect_df` is computed AFTER the spike-and-slab zeroing and the compositional renormalization of `final_parameter`: every zeroed (non-credible) row shares ONE constant value (the ratio of the two normalizers) while credible rows carry their own — repeated identical log2FC across non-credible rows is by design, not index misalignment; do not chase it as a data bug.
- Custom-genome annotation in variant pipelines (VEP `--gtf` mode vs the
  cache route, RepeatMasker Dfam partition gaps, contig-name assumptions
  in prep/plotting scripts): `references/genomics-custom-genome-triage.md`.
- Before reporting a refactor "done", deliver three things: (1) a goal
  acceptance checklist translated from the user's goal sentence (NOT from
  what you built) including a SURFACE SWEEP — grep every retired
  identifier/concept repo-wide and audit every user-visible surface
  (config templates, schemas/constraints, CLI help, docs) for the old
  shape; (2) evidence each item is checked; (3) the file list you
  added/changed/deleted. Green tests cover only what you thought of;
  retired-concept sweeps catch what the goal meant. "design 替代所有
  实验设计" meant no comparisons field in any template or schema — tests
  passing on the derivation did not make the deliverable complete. Also
  do a "what does the repo look like after me" pass: dead scaffolding,
  comment-language convention of the target directory, leftover
  transition artifacts. Do not wait for the user's grep to find these.
- When the user asks what an error MEANS, answer the meaning only and
  STOP — no fixes, reruns, or adjacent-layer investigations until they
  ask. When they ask why a mechanism is DESIGNED a certain way, answer
  from the repo's own code/comments in one paragraph, not installed-
  package source archaeology. When they propose a design change
  ("make it a parameter", "maintain a dictionary"), treat it as a design
  DISCUSSION to confirm before writing code — and present parameter
  designs as concrete config/CLI shapes for approval first when the
  change is non-trivial. A config-edit instruction already in flight is
  superseded the moment they open a design discussion ("let's discuss the
  design first") — halt the edit at once; do not complete it while the
  discussion is open, and re-derive the edit from the discussion's
  outcome. But successive mid-design clarifications are the shape
  CONVERGING, not new discussion: once the user states a final constraint
  or asks whether the task is finished, implement end to end without
  further approval seeking — never leave a confirmed refactor parked
  behind another "待确认" gate. Their pipeline's config flow: the ONE template
  JSON (config/<Workflow>.json) is the single source of truth; new
  tunables go under `Params.<module>.<rule_name>.<key>` in it — every key
  scoped to exactly one rule, no shared fallbacks (runtime override via
  `--Params.<path> '<json>'` already exists), species/genome-dependent
  defaults are auto-filled in node.py keyed by the normalized genome
  name with explicit config always winning — never propose side-car
  JSON files parallel to the template.
- When the user points at an unfamiliar artifact in their tree (a file
  they did not ask for: a summary JSON in the output root, a renamed
  deliverable), answer PROVENANCE first — who and when introduced it
  (`git log -S '<name>' -- <file>`, `git show -s <commit>`, file mtime vs
  the session timeline) — then the mechanism, then whether it changes
  their workflow. The first question is almost always "who made this and
  why wasn't I told"; a mechanism-only answer about a foreign feature
  reads as an admission of guilt. If it predates the session's work, say
  so in the first sentence.
- Mobile-element insertion (MEI) analysis from long-read SV VCFs —
  pbsv/SURVIVOR ALT sequence as the classification substrate, RepeatMasker
  at scale, TSD/polyA fingerprints and their expected miss rates,
  group-vs-polymorphism sanity for small designs, and species-aware
  enrichment routing (gseapy/Enrichr is human/mouse-only; macaque goes
  clusterProfiler + org.Mmu.eg.db + KEGG mcc):
  `references/mei-long-read-analysis.md`.
