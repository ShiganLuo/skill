---
name: code-comment-policy
description: Use when writing or cleaning code comments. Policy first.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [code-style, comments, refactoring, repo-conventions]
    related_skills: [test-scripts-stay-out-of-repo, codebase-management]
---

# Code Comment Policy & Cleanup

## Always-on rules (every code edit)

- Before writing any comment, check the repo's comment convention
  (modules.md / CONTRIBUTING / style guide). Many repos keep ONLY
  function/method docstrings and script-top docstrings (e.g. Omics
  `modules.md` 脚本撰写规范 #1); inline explanations, section separators
  (`# ---`), rationale/"why" notes, "current implementation is X" snapshots,
  and code-restating comments are banned there. When such a policy exists,
  write NO comments — put rationale in a doc (README / conventions file) or
  a docstring instead.
- Comments already in code you touch: leave them unless the task is cleanup.
- Spec beats code comments: the repo's normative docs (modules.md,
  meta_tsv_filling.md, CONTRIBUTING, schema docs) are the authority for
  semantics; code comments/docstrings are unverified and may CONTRADICT them
  (refactor commits drop opinionated claims next to the code). Never answer
  "what is the semantics / is X supported" from a comment alone — read the
  spec; when they disagree the comment is wrong, and fixing/deleting it is
  the task.
- Never WRITE assertion-style status comments ("X 已退役", "Y is the single
  entry", "Z does not exist in the repo"): status changes fastest and rots
  into lies that mislead later sessions. Status belongs in the maintained
  docs, updated with the change.
- Deletion/retirement lists in an instruction are exhaustive: "the new model
  replaces the old semantics" is NOT permission to remove old entry points
  (CLI flags, input columns, config keys) — keep entrances and behavior
  unless explicitly named for removal; prefer normalizing the old input
  INTO the new model instead of killing it.

## Bulk cleanup (when asked to strip comments per a policy)

1. Classify before deleting. KEEP: docstrings (never touched), shebangs,
   coding cookies, tooling pragmas (noqa / type: / fmt: / pyright /
   shellcheck / pragma:), author/copyright/license headers, R roxygen
   (`#'`), comment blocks directly above `def`/`class`/`@`/`rule`/
   `checkpoint` or R/sh function definitions (function-head docs — policies
   allow 功能注释 at function heads), and the first file-head block when the
   file has no docstring. DELETE: everything else — including trailing
   comments (pragmas excepted).
2. Mechanic per language:
   - `.py`/`.smk`: extract comments with `tokenize`, never regex — a `#`
     inside a string or docstring must survive. Trailing-comment strip =
     cut the line at the comment column. tokenize works on `.smk` even
     though Snakemake DSL is not valid Python (lexing only).
   - `.R`/`.r`: line-based; strip trailing comments only when no quote
     character precedes the `#`; keep blocks above `x <- function` /
     `setMethod` (R docs live in comments).
   - `.sh`: line-based + heredoc-aware (skip from `<<delimiter` to the
     delimiter line) + the same quote guard for trailing comments.
3. Put the working script in scratch, never in the repo (see
   test-scripts-stay-out-of-repo — it covers cleanup tools too).
   `scripts/strip-code-comments.py` is the reusable base:
   `python3 scripts/strip-code-comments.py /path/to/repo`.
4. Verify the sweep as ONE batched shell command (per-file tool calls waste
   the call budget):
   - `.py`: `python3 -m py_compile` + tokenize round-trip
   - `.smk`: tokenize ONLY — `py_compile` fails on `rule x:` by design; that
     failure is expected noise, not breakage
   - `.sh`: `bash -n`; `.R`: `Rscript -e "invisible(parse('f'))"`
   - `git diff` spot-checks: sampled deletions must all hit banned
     categories; sampled keepers must be docstrings/pragmas/headers.
   Pitfall: legacy Python 2 files fail py_compile with `print '...'` —
   confirm the same failure exists at HEAD (`git stash` -> compile ->
   `git stash pop`) before attributing it to the sweep.
5. Report counts (files touched, comment lines removed, per-category
   examples) and leave the tree uncommitted unless asked to commit/push.

## Misleading-comment & stale-reference audit ("check the repo for ...")

Three sweeps, in this order:

1. Assertion keywords across `.py`/`.smk` docstrings+comments and READMEs:
   退役/废弃/弃用/已删除/已移除/不再支持/唯一入口/同语义/仅支持/deprecated/
   obsolete/no longer. Hits are candidates, not findings — verify each claim
   against the spec or the tree before calling it wrong.
2. Every repo path referenced in comments/docs: resolve against THREE roots
   (referencing file's dir, repo root, repo root with the top-level vendor
   prefix stripped) and report only refs failing all three. Kill false
   positives first: substrings of longer names (`TEtranscripts/` contains
   `scripts/`), upstream URLs (github.com/.../docs/...), template
   placeholders in how-to docs (modules/example/example.smk), variable-based
   example paths (`$D/...`), and run-record scripts quoting ANOTHER
   machine's absolute paths (that is provenance, not a broken ref).
3. Suspect-commit archaeology: `git blame` one hit, then `git show` the
   commit — a bad assertion is usually one of a family (false claims plus
   references to files the same commit deleted or renamed); audit that
   commit's whole added-lines set and the sibling repos' same-named files.

Dispose by class:

- Claim contradicts the spec → delete or correct the claim (pure deletion
  preferred; no replacement commentary).
- Path wrong but target exists → fix the reference INCLUDING THE CODE
  WIRING. A README "known issue: .smk points at X, script is at Y" note is a
  documented wiring bug: fix the .smk path, then retire the note.
- Target deleted → this is a dead FEATURE (rule wired to a removed script,
  config/schema Params for a removed rule). Report with options (align with
  the simplification that removed it / restore / rewire) and get a decision;
  feature retirement is never authorized by a cleanup instruction. When the
  decision lands, remove the WHOLE family: rule, aggregation inputs, config
  + schema Params blocks, env deps used only by it, README mentions.

Verify: py_compile + tokenize on touched code, json.load on touched JSON,
re-run sweep 2 and report the surviving false-positive classes explicitly.
