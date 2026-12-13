---
name: code-conventions
description: Use when writing or editing code or tests. Minimal comments.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [code-style, comments, testing, repo-cleanliness, user-preference]
    related_skills: [safe-file-editing, never-overwrite-user-files, code-review]
---

# Code conventions for this user's repos

## When to Use

Any time you write, edit, refactor, or clean code in one of the user's
repositories — including comment cleanup, generated scripts, and one-off
fixes. Load before the first edit, not after the user complains.

Always-on rules for writing or editing code in the user's repositories.
The repo's own convention doc (e.g. `modules/modules.md` 脚本撰写规范) is
authoritative where present — read it before style decisions.

## Comments: functional comments only at function/script heads

- User's code style is English throughout — error messages, log strings,
  CLI help and comments in English (user correction 2026-12: "你应该英文
  提示,没看到我连注释写的都是英文吗"). Never add Chinese strings to code;
  Chinese only for user-facing chat replies and thesis prose.
- Keep only: ① function/method docstrings (what it does, params with units,
  returns, when empty/raises); ② file-top docstrings (whole-script purpose).
  Also keep: shebangs, coding cookies, tool pragmas (`# noqa`, `# type:`,
  `# fmt:`, `# shellcheck`), attribution/copyright headers, R roxygen `#'`.
- Never write / delete when cleaning: inline `#` explanations, section
  separators (`# ---`, `# ====`, `# ###`), rationale/background/design
  motivation, "current implementation is X" snapshots, comments restating
  the code. Explanations live in docs (README / conventions doc) or
  docstrings — code states facts, "why" belongs to docs.
- This user enforces this strictly and will call out comment noise
  ("不要到处注释"). When in doubt, leave the code uncommented.

## Test and verification scripts never enter repos

- No `tests/`, `*_test.py`, `test_*`, or ad-hoc check scripts anywhere in a
  working tree — not even temporarily. Write them to scratch
  (`$BH_AGENT_WORKSPACE` / `~/.hermes/cache/scratch`) and reference the repo
  via absolute paths.
- Pre-existing test files are the repo owner's; leave them alone.
- If a change seems to warrant permanent in-repo test assets, ASK first.

## Deletion/replace scope

- When told to delete or replace X, touch exactly X. "完全删除 X" does not
  license touching adjacent, similarly-named features — two input paths with
  overlapping names are two features; confirm which one is named.
- Before claiming a design gap or "this is broken", read the actual wiring
  (who writes/reads which field, the call chain) first — the code usually
  answers the question; do not open design questions it already settles.

## User-facing errors

- CLI 入口的失败提示沿用仓库既有约定(如 run.py 的 `logger.info("Error: ...")` + `exit(1)`),句式照抄同文件相邻错误。
- 用户内容类输入(JSON/TSV/配置)在加载点捕获解析失败并按病因分类提示(文件为空/UTF-8 BOM/解析行列/不可读),绝不让原始解析器 traceback 当提示语。
- 提示语验证要按失败类逐个真实跑一遍输入(空/带 BOM/语法错/合法/缺失);py_compile 只证明语法,看不到提示效果。

## Deliverable docs

- Produce exactly the sections/structure requested ("文档就两个部分" means
  two parts). No decision logs, process narratives, verification records, or
  filler. Terse tables/lists over prose.

## Verification matrix after code edits

- `.py`: `python3 -m py_compile`. `.smk`: tokenize-level check or a snakemake
  smoke — NOT py_compile (Snakemake DSL; `rule x:` is not Python and will
  "fail" compilation). `.sh`: `bash -n`. `.R/.r`:
  `Rscript -e "invisible(parse('f'))"`.
- On failure, decide pre-existing vs introduced BEFORE fixing: compile the
  `git show HEAD:<file>` version the same way (or `git stash` + rerun). Same
  failure at HEAD = pre-existing bug — report it, don't blame the edit.
- `git diff --name-only` in a repo root MISSES submodule working trees and
  untracked files — walk the filesystem when sweeping a whole repo, and
  verify those files too.

## Behavior-preserving refactors (函数化拆分 / code motion)

- Acceptance gate is byte-identical products. Before editing, run the
  unmodified target twice to establish which outputs are run-to-run stable,
  then cmp post-edit outputs against that matrix (TSV/PNG stable; PDF/PS/EPS
  carry /CreationDate; SVG has random per-figure ids). Full recipe:
  `references/byte-identical-refactor-verification.md`.
- Repo `modules.md` 函数化 caps entry functions (main/run) at ~30 lines of
  pure orchestration; audit function sizes with `scripts/long_function_audit.py`.
- When finishing a partial migration (imports pointing at missing modules,
  orphan helper files, half-rewritten headers), inventory the tree's imports
  first (grep + ast) and delete the superseded half-products — completing on
  top of a half-migration leaves two competing helper layouts.
- Shared helpers: one canonical copy per utility (logger, format constants,
  validators); scripts import from that one helper only, never from packages
  outside the module dir (self-containment, modules.md rule #0).

## Mass comment cleanup procedure

1. Inventory comment lines per file first and report scale before deleting.
2. Classify per the comment policy; keep-list lines survive even inside
   blocks being deleted (check per line, not per block).
3. Python/Snakemake: delete via `tokenize` COMMENT tokens (string-safe;
   docstrings are STRING tokens and never touched); strip trailing comments
   by cutting at the token's column, except pragmas.
4. R/sh: line-based; preserve function-head comment blocks (block whose next
   code line is `def`/`class`/`rule`/`x <- function`/`name() {`); skip sh
   heredoc bodies (`<<-?['"]?(\w+)` … delimiter line); strip trailing
   comments only when no quote appears before the `#`.
5. R multiline strings can contain lines starting with `#` — line-based
   deletion breaks them; always follow with Rscript parse of every touched
   `.r` (this is why step 4 uses line starts only).
6. Verify with the matrix above, spot-check diffs against the policy
   (deleted = banned categories only), then run the repo's own smoke.

`scripts/clean_comments.py` implements steps 2–4 (pass the repo root as argv).
