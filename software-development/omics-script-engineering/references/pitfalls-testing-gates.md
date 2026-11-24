# 测试与验收门槛

Trigger: writing smoke tests, running --test, verifying outputs, convention reviews.

- A smoke test asserting an output was NOT created ("dry-run must not
  create the outdir") must delete any leftover of it first — with the
  house skip-existing default the second run's pre-state differs from the
  first, and the assertion fails only on reruns.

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
  when node.py changed: `run_module.py --test <module>` (parse), then
  `run.py --test <workflow>`, grepping the dry-run log for the rule's job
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
  converges.
