---
name: never-overwrite-user-files
description: Use before writing over existing files. Redirect to scratch.
version: 1.0.0
author: hermes
license: MIT
metadata:
  hermes:
    tags: [safety, files, data-integrity]
    related_skills: [concise-execution, debugging]
---

# Never overwrite user files

## When to Use

Before any write whose target path already exists and was not created by this
run — regenerating metas/tables, re-running a generator with `-o`, verifying by
re-executing the user's own command, or editing files under data/deliverable dirs.

A regeneration, test, or verification run must never write to an existing file the user owns (deliverables, data dirs, their named outputs). The file may contain hand-entered data that a generator's fresh output silently destroys.

- If the target path exists and was not created earlier in this same run, redirect the output to the scratch dir, verify there, then ASK before replacing — or write a sibling (e.g. `meta.tsv.new`) and let the user merge.
- Pipeline test/dry-run/smoke modes are write runs in disguise: they create
  placeholder files over declared output paths and their cleanup deletes
  whatever sits there, real deliverables included. Before any test
  invocation, find where the harness writes (config `outdir`, `-o`, target
  paths) and point ALL of it at scratch; a test against a config that pins a
  real outdir is an overwrite run.
- Re-running a generator against its own output path (e.g. `gen_meta.py -o meta.tsv` over a hand-filled meta.tsv) clobbers manual columns (group/design/strain/...) with no backup; the loss surfaces later and is unrecoverable.
- When the user asks "why did X happen", answer the question first — do not fix it by re-running their command into their file.
- Before any in-place edit of user data, copy a backup (`cp f f.bak_YYYYmmdd`) and mention it.
- When a corrected/regenerated product must REPLACE what a pipeline or tool reads, swap instead of overwrite: `mv f f.bak` (rename in place — dirs too), then `ln -s <absolute corrected path> f` under the original name. Consumers keep their paths, the old artifact stays recoverable, and the swap verifies cheaply (`readlink` + size/md5 against the source).
  - EXCEPTION (user-stated 2026-11-24): `/data/16T/luosg/data/毕业论文.docx` — edit in place, NO backup; the user keeps local copies and explicitly said 直接覆盖就行.
- Data dirs (`/data/...`, `~/data`) and named deliverables are always user-owned; scratch (`$BH_AGENT_WORKSPACE`, hermes scratch) is the only safe target for throwaway output.
- Cleanup is scoped to files created THIS run. Never `rm -rf` a pre-existing shared directory (e.g. a repo `output/`) because your run dropped one receipt into it — list its contents first; if anything predates the run or you did not create it, delete only your own files or ask. A broad `rm -rf` on such a directory destroyed other sessions' configs and test outputs unrecoverably (observed 2026-11-29).
- A user-ordered bulk deletion of pre-existing results is allowed, but make it auditable: write a removal manifest (`du -sh` + `find -type f` per target) to a log file beside the tree BEFORE deleting, `rm` an explicit path list (no globs), and verify the keep-set is intact afterwards.
