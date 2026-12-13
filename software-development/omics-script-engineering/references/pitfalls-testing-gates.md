# 测试与验收门槛

Trigger: writing smoke tests, running --test, verifying outputs, convention reviews.

- `run_module.py --test dag` EXITS 1 on an InputFunctionException raised by
  a config-gating input function (`_require`/ValueError naming a config key):
  the "input-function errors are PASSES" contract does NOT make the harness
  exit 0. Fixture-layer fix: fill the module_test config so the input
  function resolves (two-group `groups` dict with the harness's
  TestSample1/TestSample2 ids, `genome.fai_index` at a real tiny file under
  `assests/test/data/.../genome.fa.fai`), never rely on the error being
  tolerated. A fig-rule input function raising on empty groups is correct
  fail-fast for production runs — keep it, fix the fixture instead.

- A smoke test asserting an output was NOT created ("dry-run must not
  create the outdir") must delete any leftover of it first — with the
  house skip-existing default the second run's pre-state differs from the
  first, and the assertion fails only on reruns.

- A numerical ESTIMATION engine (deconvolution, fraction/proportion
  scoring, fitted profiles) is not verified by "it ran and wrote tables" —
  real data cannot falsify the math. Build a synthetic fixture with
  PLANTED truth (known mixtures/profiles plus noise), run the engine
  through its real CLI end-to-end, and assert every estimate recovers its
  planted value within a stated tolerance in EACH supported input mode
  (calibrated numeric input tight, e.g. <1e-3; marker/score input looser,
  e.g. <0.05). Report the recovery numbers as the verification basis; a
  real-data run produces plausible-looking tables either way.

- When a new convention must hold in EVERY run block (a judgment line, a
  guard), enumerate subjects by STRUCTURE over the whole tree first
  (`^\s*shell\(` sites across all `.smk`) — scoping the sweep to the files
  an earlier refactor touched leaves every untouched module silently
  old-shaped, and parse tests won't flag it (the old shape is valid
  Python); a delegation spec's module list is a floor, not the
  enumeration.

- Before smoke-testing a downloader against a public FTP directory, list
  entry sizes first (mlsd); public roots often carry multi-GB speed-test
  files that will hang a directory-download test.

- Test mode (`run.py --test`, `--script-only`, `OMICS_SCRIPT_ONLY=1`) =
  receipts WITHOUT execution: the run block keeps its normal dual-write
  and ends with `if SCRIPT_ONLY: script_only_touch(output) / else:
  shell(...)`. The placeholder touch is REQUIRED, not forbidden: without
  output placeholders every job dies with MissingOutputException and
  snakemake skips all downstream jobs, so receipts cover only the DAG
  roots while a MissingOutputException-exempting PASS judge reports green
  anyway — always verify receipt COUNT against job stats, never trust the
  green alone. `script_only_touch` (common.smk) creates only MISSING
  outputs (never touches existing real results, so real mtimes are safe),
  records them to `log/cmd/.script_only_placeholders`, and run.py deletes
  every placeholder after the run — zero residue. Input side: test mode
  auto-creates empty placeholders for meta-referenced paths
  (`run.py touch_test_inputs`; the meta's recorded path is authoritative,
  relative paths anchor to the meta file's own directory) — placeholder
  data is runtime-generated and gitignored, only `assests/test/meta_*.tsv`
  are tracked. Gate run-block content validation (parsing input file
  contents) behind `if not SCRIPT_ONLY` — placeholders are empty by
  design. Give receipt writes their own
  `os.makedirs(os.path.dirname(...))`: snakemake creates only
  declared-output dirs and receipts often sit elsewhere. In script-only
  mode skip the conda/apptainer backend entirely (no tool executes; env
  building otherwise dominates the runtime). The receipt set is the
  parameter-passing regression artifact: diff receipts across versions to
  prove a param refactor preserved command semantics. Spec:
  `modules/modules.md` §测试模式.

- A script that runs several sub-analyses inside ONE rule invocation
  produces more than its `output:` block declares — those extra directories
  are invisible to the DAG (nothing requests them, per the repo's
  outputs-drive-the-workflow rule) AND unregistered in node.py, so they
  exist only as side products that vanish on the next wipe. When a rule's
  script writes analysis subdirs (TE enrichment, per-SV stats), declare
  each as a `directory()` output of ITS rule, add them to the
  `<module>_result` aggregate, and register them in the
  `run<Workflow>()` outfiles loop in the SAME change — a wiring harness
  with hand-built configs will not catch the gap because it never loads
  the module's own json/schema.

- Output-completeness ground rules (partial outputs from killed runs,
  zero-parse success, never-produced declarations, layout staging with
  receipt-contained relocation): `references/output-completeness.md`.

- Unattended chains of long compute steps must gate each next step on a
  completion marker in the step's own log (the tool's final output line),
  not on the process vanishing — a killed or OOMed process is
  indistinguishable from a finished one from the outside; if the marker is
  absent, redo the step before chaining.

- A scratch verification harness that `shutil.rmtree`s its scratch dir on startup must keep its own stdout/stderr/log files OUTSIDE that dir — a shell redirect opened before the process starts points into a directory the harness then deletes, so the run leaves no log behind and reports a misleading exit code. Redirect to a path beside the scratch dir, or recreate the dir before opening any log.

- Re-running an analysis after fixing the PARSER of a tool's raw output:
  do not re-pay the tool. Gate the expensive step on its existing raw
  output file (RepeatMasker's `ins.fa.out`, a blast table) — reuse when
  present, run only when absent — and seed the scratch rerun dir with a
  copy of the cache; the rerun drops from tens of minutes to seconds.
  Then verify the fix against the FULL raw file (parsed-row count plus
  zero structural-impossibility labels), not a sample.

- A convention-compliance review ("does X follow the rules?" / 找出哪里不遵循)
  is REPORT-FIRST: enumerate the violations with file:line anchors and the
  governing modules.md rule, flag which fixes have fallout (e.g. output-path
  changes that touch node.py registration), and WAIT for the user to
  confirm scope before editing. Same gate after the user corrects your
  UNDERSTANDING rather than the code: re-state the derived understanding
  and get a yes before executing — asking one clarifying question there is
  cheaper than a wrong mass edit the user must revert. When the user then
  approves the fix list ("同步修"), the fix set is the WHOLE module in one
  change: root `<m>.smk` AND `<m>/polygenomes/<m>.smk` (both are loadable
  entry points — `run_module.py --snakefile` runs either — so a fixed root
  with a stale sibling re-manifests every bug the moment the other variant
  runs), the json/schema pair, the env def/dockerfile, and the node.py
  outfiles registration for any output-set change. Verify with BOTH gates
   when node.py changed: `run_module.py -m <module> --test` (parse), then
   `run.py -w <workflow> --test`, grepping the dry-run log for the rule's job
  block to confirm each newly registered target appears in its output
  list — the module gate never loads node.py.

- A repo-wide convention sweep scales by SPLITTING the findings into a
  MECHANICAL batch (redundant imports, receipt-name wildcard embedding,
  hoisting log-prep before try, missing plain-script copies — scriptable,
  shape-identical across files) and a PER-FILE batch (script-header
  rewrites, error-handler rewrites, redirect fixes — each module's command
  assembly differs). Write the lint as a scratch script that outputs
  machine-readable findings, run it before AND after each batch to measure,
  execute the mechanical batch by transform + full-parse + one end-to-end
  fixture, and expect the linter to leave false positives (multiline
  constructs beyond a line regex; group-level rules with no wildcard to
  embed) — verify each residual by hand before reporting it as a real
  violation. Never start the per-file batch until the mechanical one is
  landed and green. Execute the batches as parallel subagent waves, each
  wave's spec written to a scratch FILE and referenced by path in the task
  (inline task prose loses code blocks to JSON escaping and detail to
  truncation), scoped per directory so partial progress survives; when a
  scope correction lands mid-wave, steer the running children immediately,
  then repair their output as one batch — and a mass
  `git checkout <baseline> -- <paths>` revert must be scoped to files no
  live child is still writing (it silently discards a sibling's landed
  work) — and when the user wants a
  comparison anchor, commit a clean baseline BEFORE the first wave so any
  reversion diffs against it.

- `run_module.py --test` harness gaps (baseline-identical, not product
  defects): its `default_targets` extractor reads only LITERAL output
  strings — outputs built with `+ <config var>` (bamCoverage `bw_suffix`,
  pbmm2 `_out_suffix`) or conditional expressions (hiphase
  `output_substring`) yield "No output patterns generated", and literal
  outputs carrying a free non-sample wildcard (`.{hap}.bam`) make the
  generated wrapper die with WildcardError. Two more invocation artifacts:
  the genome axis comes from `genome_paired/single_samples` keys ONLY — a
  polygenomes module whose template json carries the axis solely under
  `comparisons.<genome>` expands zero patterns ("No output patterns
  generated" before any DAG work), so put the sample keys in the template
  too; and always pass `-o <abs outdir>`, because the generated wrapper's
  relative `output/.../.run_module/all.smk` resolves against the wrong cwd
  when the test runs from scratch and dies with 'Snakefile not found' —
  not a wiring error. The test-path injector fills only
  schema fields carrying a `"path": "file"`/`"dir"` marker — an unmarked
  reference-file field stays null and its `_require` fails with "Missing
  reference file", so mark every such field (and even then it fills
  `genome.fasta` but NOT `genome.fai`, so fdr-mode `ft_call_peaks` stops
  at its `_require` check). Workarounds: pass `--rules <rule>` to target
  one rule, and give the fai via `--config` overlay pointing at an
  existing `assests/test/data/ref/` placeholder. And schema-declared `path`
  fields get placeholder paths even when the template value is null, so a
  mutually-exclusive optional input pair arrives with BOTH branches set in
  test receipts — keep the exactly-one check in the engine and/or input
  function (fail at DAG build or engine start), because the test DAG
  exercises only the  both-set path and cannot prove the XOR. Attribute any such
  failure with a `git worktree add <scratch> HEAD` baseline run before
  calling it a regression. For a NON-sample-axis module (custom wildcard
  axis), bind the axis with a concrete `--target <outdir>/<axis_value>/<file>`;
  and to build the DAG PAST `_require` input guards for positive wiring
  evidence, overlay the config with `path/to/...` template values in the
  input maps — the missing-input placeholder machinery then stubs the
  files and the whole output set expands (with the stock template the
  `_require` stop is a contract PASS but proves no output expansion).
  The machinery catches ONLY MissingInputException: a per-sample input
  lambda that dict-looks-up a sample→path map raises KeyError, surfaces
  as InputFunctionException, and kills the DAG before any placeholder
  can be created — resolve wildcard-rule inputs to PATH-PATTERN strings
  (missing files get stubbed inside test_roots) and reserve map lookups
  for wildcard-free rules.
  `--test shell` with a config pointing at REAL fixture files exercises
  the run block end to end (command assembly, receipt dual-write,
  SCRIPT_ONLY touch of every declared output) without executing the tool —
  read the generated receipt to verify every flag landed.

- **测试套件写进仓库根 = 调用方的错，不是流程代码的错。**
  run.py/run_module.py 的 snakemake 子进程 cwd 固定是仓库根；任何相对路径
  值（logdir 默认 `"log"`/`"logs"`、未覆盖的 logdir_combine）都会落进仓库。
  真实运行的 raw.json 里这些键是填好的——把事故归因为“subworkflow 默认值
  该改”是甩锅给代码。规矩：① 放量前先单件试跑，找 stray 文件 + `git status`
  确认产物落点（-o/OUTDIR_ROOT/logdir 全绝对）再跑全量；② 跑完必须
  `git status` + `ls` 仓库根清点零残留，跑完≠清点完；③ 发现污染先查自己的
  调用参数,修调用,不动业务代码。

- A smoke/wrapper shell script must never name a variable `GROUPS`
  (or another bash-reserved name: `BASH_*`, `UID`, `EUID`, `PPID`,
  `RANDOM`, `SECONDS`, `LINENO`, `PIPESTATUS`): the assignment silently
  no-ops and `$GROUPS` expands to the numeric GID array, so an intended
  JSON argument reaches python as digits and dies as `--groups expects a
  JSON object, got int` — a parse error that points away from the real
  cause. Use a distinctive name (`GRP_JSON`, `BAMS_JSON`).

- A verification script that greps engine output in a pipeline must
  merge stderr (`2>&1`) before the grep: setup_logger's console handler
  writes to stderr by default, so `run ... | grep "cache hit"` sees an
  empty stdout, grep exits 1, and `set -o pipefail` silently aborts the
  script mid-loop — the run looks like an engine failure when the grep
  stream was wrong. The same trap hides expected output from the
  assertion, so assert on a redirected log file or grep `2>&1`.

- A sweep or relaunch is not "running" until its script and process
  verifiably exist: a call rejected at parameter validation executes
  NOTHING (a script-writing heredoc inside it never ran), and an errored
  background launch still returns control. Before telling the user a
  re-test is in flight, `ls` the script and check the process table —
  write such scripts with `write_file` (creation separately verified)
  rather than shell heredoc.

- A scripted regex transform over receipt-writing code (or any generated
  code shape) needs three gates before "done": repo-wide grep for the old
  token, `--list-rules` parse of EVERY touched file, and ONE converted rule
  executed end-to-end — parse-clean does not catch codegen bugs such as a
  lost f-string prefix (which yields literal `{wildcards.sample_id}`
  filenames) or a multiline `os.path.join` the regex skipped. Before
  introducing a shared symbol across N files, grep the targets for existing
  LOCAL variables of the same name — a local `cmd_dir` shadowed the new
  helper and produced half-rewritten lines that only the end-to-end run
  caught. Two more codegen failure modes from bulk transforms: HOISTING
  lines across an indent boundary (out of a `try:` into the rule body)
  must dedent only the relative extra indent — a naive dedent strips the
  `run:` block's base indent and the file dies at parse with "Expecting
  rule keyword"; and name-segment rewrites pass through broken mid-states
  (`NAME_{wc}.sh_{ts}`), so finish with a terminal filename-shape grep
  (every RECEIPT_DIR join ends `.sh`, no `.sh_` infix) instead of trusting
  each intermediate replace. When a transform still misfires, read the
  damaged site and hand-patch — never re-run the same regex hoping it
  converges. Gate per BLOCK as well as per file: after a run-block
  transform, wrap each block body as a function body and `compile()` it,
  and assert every logger name a block references is ASSIGNED in that
  block — file-level parse gates pass name-resolution landmines (a
  shadowed module import inside a long function, a `rule_logger.error`
  with no same-block assignment) until the error path first runs. Anchor
  any clause insert (finally, except) at the indent level of its own
  `try`, not at the first regex-matched `except` — nested try/except
  clauses swallow the insert and only the per-block compile gate catches
  it.

- **Figure byte-locks compare CONTENT, not container bytes.** PNG container
  bytes drift with the zlib build even at identical pixels (same
  matplotlib), and PDFs embed CreationDate/ID — `cmp` false-fails every
  behavior-preserving figure refactor. Gate figure products by: TSV/JSON
  `cmp` exact; PNG decompress + compare the CONCATENATED IDAT stream
  (pixel-exact); PDF decompress + compare FlateDecode content streams,
  ignoring the Info dict. Only when content is identical does a
  container-byte diff mean anything.

- **A precision-changing optimization cannot pass a byte-identity gate by
  construction.** When a memory/speed fix must move big working matrices
  to float32 (or reorder floating-point reductions), lock behavior with a
  small end-to-end fixture run BEFORE the change, then gate after on
  NUMERIC tolerance (e.g. 1e-4 relative) across every table and say the
  precision change explicitly in the report. Layout-only changes
  (materializing a slice once outside a loop, batching without arithmetic
  reorder) must stay byte-identical — a byte mismatch there is a real bug,
  not float noise.

- **Fixing a branch the live pipeline never exercises: prove equivalence,
  not plausibility.** A dormant branch (e.g. a second data-source path) is
  still shipped code; a code read cannot show it now matches the working
  path. Probe BOTH branches with identical inputs (synthetic fixture with
  planted structure + the real subset behind the deliverable), assert
  table-level equality column by column, and recompute one delivered
  artifact through the fixed branch — exact match on serializable tables,
  float-noise tolerance (~1e-15 relative) where refits are not
  bit-deterministic. Two companion rules: a minimal duck-typed shim must
  implement EVERY operation the consumer performs on the shimmed value
  (grep the consumer's call sites before shipping the shim); and a
  memory-freeing slice that drops the data axis silently drops the
  metadata axis too (free `X` via `X = None`, never `adata[:, :0]`).
