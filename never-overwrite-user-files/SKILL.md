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
- Re-running a generator against its own output path (e.g. `gen_meta.py -o meta.tsv` over a hand-filled meta.tsv) clobbers manual columns (group/design/strain/...) with no backup; the loss surfaces later and is unrecoverable.
- When the user asks "why did X happen", answer the question first — do not fix it by re-running their command into their file.
- Before any in-place edit of user data, copy a backup (`cp f f.bak_YYYYmmdd`) and mention it.
- Data dirs (`/data/...`, `~/data`) and named deliverables are always user-owned; scratch (`$BH_AGENT_WORKSPACE`, hermes scratch) is the only safe target for throwaway output.
