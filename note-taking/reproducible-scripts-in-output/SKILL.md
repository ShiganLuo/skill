---
name: reproducible-scripts-in-output
description: Use when finishing tasks. Ship scripts to <outdir>/scripts/.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [deliverables, scripts, reproducibility]
    related_skills: [never-overwrite-user-files, omics-script-engineering]
---

# Reproducible scripts go to the output directory

## When to Use

On finishing ANY task that produced results (analysis, figures, tables,
reports, transformations) — before reporting done.

User-stated standing rule (2026-11-28, "不管你做任何任务都需要产出可复现脚本到
输出目录让我审核"): EVERY task that produces results — analysis, figures,
tables, reports, transformations — must ship its reproducible scripts inside
the OUTPUT/deliverable directory itself (e.g. `<outdir>/scripts/`), not only in
a repo and never only in scratch. The user reviews scripts next to the results.

**`<outdir>` = the output directory the USER specified for the task** (the
target/deliverable directory named in their request), NOT the pipeline's or
workflow's global outdir (user correction 2026-11-28: "outdir应该指的是我指定的
outdir,而不是流程的outdir"). When a task targets a specific results folder
(e.g. one unit dir), ship `scripts/` under THAT folder.

- Copy the final versions of every script that produced or verified a delivered
  number into `<outdir>/scripts/` (engines, figure scripts, verification/probe
  scripts that generated evidence quoted in the report, runner shell scripts).
- A one-off probe script that produced evidence cited in a deliverable is no
  longer "scratch-only": deliver it in `<outdir>/scripts/` too (the repo-clean
  rule for scratch probes still applies — do not commit it to the repo).
- The runner in the output tree references the `<outdir>/scripts/` copies so
  the output dir is self-contained for review.
- Custom analysis figures/tables produced for a specific pipeline unit go
  INSIDE that unit's output dir (subject-matched, e.g.
  `<contrast>/<CellType>/`), with the data TSV beside the figure and the
  scripts under `<unit>/scripts/` — figure + data TSV + scripts is the
  unit-level deliverable triple. A free-floating analysis/ scratch folder
  for such deliverables gets relocated by the user to the unit dir.
- The report's 产物 section lists the scripts dir explicitly — and every
  deliverable (dir or file) with its FULL absolute path, never a
  `<base>/...` shorthand: the CLI has no attachment channel, so shorthand
  listings cost the user a follow-up question.
- In ADDITION to repo placement where repo conventions require it (Omics
  module bin scripts stay in the repo as canonical copies).
