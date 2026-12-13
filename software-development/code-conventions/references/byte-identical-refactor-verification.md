# Byte-identical verification for behavior-preserving refactors

Use when a refactor must leave every product byte-identical — 函数化拆分,
code motion, extraction/rename passes ("重构只动结构不动行为").

## Procedure

1. Fixture in scratch (`~/.hermes/cache/scratch/<task>/`), never in the repo.
   Coverage bar: >=2 chromosomes/scaffolds, multiple records per region so
   main paths execute, gz inputs where accepted, both cheap option branches
   (with/without an optional input). Plotting scripts: pass
   `--format png --format pdf`.
2. Determinism baseline FIRST: run the UNMODIFIED target twice with identical
   commands (out_pre1/, out_pre2/). Classify every output — this is the
   acceptance matrix:
   - TSV/JSON/text: must be byte-stable run-to-run. If not, STOP: cmp cannot
     judge a refactor against a non-deterministic script.
   - PNG (matplotlib Agg): byte-stable.
   - PDF/PS/EPS: embed /CreationDate and differ run-to-run; accept "differs
     only in date fields" + non-empty, or pin SOURCE_DATE_EPOCH=0.
   - SVG: matplotlib per-figure random ids (svg.hashsalt) — not byte-stable;
     judge like PDF.
3. Refactor as pure code motion: statements verbatim — no renames, no changes
   to expressions, error/log text, output formats/columns, defaults, CLI.
   New functions get PEP 484 signatures + an English docstring only.
4. Gates: `python -m py_compile`; `--help` exits 0.
5. Re-run the identical command (out_post/), cmp against out_pre1/ per the
   step-2 matrix. Any mismatch = fix until identical; never loosen the
   criterion.
6. Diff audit: added lines are only moved code, signatures, docstrings;
   every removed line reappears verbatim somewhere.

## Special cases

- External tool binary missing: put a deterministic stub executable in
  scratch and run pre AND post through the same stub — the comparison stays
  valid because both sides execute the same subprocess path.
- Library without CLI: verify through its consumers — build or reuse consumer
  fixtures, take goldens before the edit, cmp after. A consumer that was
  itself just refactored is fine if its outputs were already verified.
- Multiprocessing output: same determinism bar; if row order varies run to
  run, STOP and report rather than sorting into agreement.

## Batch review (controller side)

After a parallel subagent refactor batch:
- rescan function sizes (`scripts/long_function_audit.py` in this skill);
- sweep py_compile + --help over every touched file;
- grep the diff for added `#` comments and forbidden imports
  (`src.common`, repo-root sys.path inserts);
- check entry functions (main/run) against the repo's orchestration cap
  (~30 lines in modules.md 函数化);
- a child's "cmp_identical: true" self-report is not the review.
- The audit script reports line counts only; exemptions are judgment calls
  (argparse boilerplate, verbatim vendor copies, genuinely
  single-responsibility loops) — adjudicate per the repo spec.
