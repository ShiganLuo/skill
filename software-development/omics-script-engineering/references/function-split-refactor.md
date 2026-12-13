# 函数化拆分与行为保持重构 (function-split refactor protocol)

Trigger: splitting run()/main() monoliths or over-long functions per
modules.md「函数化与功能化(强制)」; any behavior-preserving structural
refactor of bin/ engines; bug fixes that change behavior by design.

## Acceptance bar (self-audit before reporting)

- Entry `run()`/`main()` ≤ 30 lines of pure orchestration (parse -> call
  stage functions in order -> write outputs -> final log). No data
  branches, plotting detail, or row-level loops inside it.
- Stage functions: single responsibility, verb-first names
  (load_*/prepare_*/compute_*/write_*/draw_*/save_*). A loop whose inline
  per-item block is a substantial distinct step (classify/score/test ONE
  item) gets that step extracted (_test_one_pair, _score_site_window).
- Leftovers >50 lines only for a genuinely single streaming loop or
  decision cascade; name the exemption in the report. Exempt entirely:
  `parse_args` (argparse boilerplate), verbatim-copy helper modules (must
  stay re-syncable against src), pure decision procedures.
- Plot functions decompose 布局 -> 各面板绘制 -> 注记 -> 保存; plot
  stages consume precomputed tables only (aggregation lifted to
  compute_*).
- New functions: PEP 484 annotations + English what/params/returns
  docstrings, NO other comments. Pure code motion: statements verbatim —
  no renames, no changed messages/formats/defaults/CLI/draw order.
  Allowed mechanical adaptations (closure -> top-level helper, args
  namespace -> typed params) must be called out in the report.

## Golden byte-compare protocol (per script, before/after)

1. Fixture in scratch (`fnsplit_<script>/`): >=2 chromosomes, multiple
   records so the main paths execute, gz inputs where accepted; plotting
   scripts pass `--format png --format pdf`.
2. Stability baseline: run the UNMODIFIED script TWICE. Non-figure
   outputs must be byte-stable run-to-run; never cmp log files (they carry
   timestamps). Figure-compare mechanics (PNG zlib container drift, PDF
   Info dict) per the "Figure byte-locks" bullet in
   `pitfalls-testing-gates.md`; run-to-run on one host/build, PNG is
   cmp-exact and PDF differs only in embedded `(D:...)` timestamps, so
   timestamp-stripped PDF equality is the practical gate. If even TSVs
   differ run-to-run, STOP and report the engine non-deterministic.
3. Golden = out_pre1. Refactor. `py_compile` + `--help` exit 0.
4. Re-run the identical command; cmp every product: TSV/JSON exact, PNG
   exact, PDF/SVG at baseline stability level. ANY mismatch = fix until
   identical; never loosen the criterion.
5. Multi-round refactors DOUBLE ANCHOR: a fresh run of the pre-round code
   must equal the ORIGINAL golden before the next round edits; post-round
   must equal both. Reusing earlier scratch goldens makes round 2+ a
   cheap re-verification and catches drift from concurrent sessions.

## Scaling: parallel per-file subagent waves

Each task is self-contained per file: fixture + golden with the CURRENT
code -> refactor -> re-run -> cmp -> report JSON (extracted functions,
verification booleans). Independent files run in parallel waves; but
serialize any task that EXECUTES a file (golden replays, consumer
verification) against tasks EDITING that file — touch includes execute.
A residual-size second round (>50L leftovers) re-verifies against the
first round's goldens.

## Bug-fix variant (behavior change by design)

Three gates: (1) REPRODUCE the pre-fix failure on a new fixture and
capture the exact error text (proves the diagnosis); (2) regression:
every previously-working path byte-identical via the golden protocol;
(3) CONTROL ORACLE when the fix concerns skipped/optional data: fixed
code on fixture-with-X and fixture-with-X-deleted must produce
byte-identical outputs (X contributes exactly nothing). Identity-
bookkeeping fixes (id renumbering, registration reordering) pass the
oracle only when relative order is preserved — verify float
accumulation order is invariant or the byte gate false-fails.

## Pitfalls

- Replaying a command reconstructed from a log's `Command:` line: the
  first token is the SCRIPT path, not the interpreter — prepend
  `[python, parts[0]] + parts[1:]`, never overwrite parts[0] (python
  then tries to execute the first input file as a module).
- Take the fresh pre-edit anchor even when goldens exist: a concurrent
  session may have drifted the file since the golden was made.
- A half-finished import migration shows as imports pointing at
  misspelled or nonexistent modules; grep the import graph and establish
  ground truth before assuming the tree runs at all (see rule #0
  convergence in SKILL.md step 4).
