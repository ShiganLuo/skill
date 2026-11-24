---
name: algorithm-source-deep-dive
description: "Use when explaining an algorithm from source code (源码解读/深度理解)."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [source-code, algorithms, documentation, demo, teaching, bioinformatics]
    related_skills: [codebase-management, omics-script-engineering, spike]
---

# Algorithm Source Deep Dives

Explain how a library implements its core algorithms by (a) reading the real
source with file:line precision, (b) building a runnable demo that calls the
library's INTERNAL functions on synthetic data with known ground truth, and
(c) writing a professional markdown document whose every numeric claim was
measured, not theorized. Deliverables go in a dedicated directory beside the
user's other work (e.g. `<report_dir>/<tool>_demo/`), not scattered in
scratch. Start from `templates/demo_skeleton.py`.

## When to Use

- "我这有 X 的源码,能否通过代码的方式让我深入理解一下,同时输出专业的 markdown 文档"
  — explain an algorithm/tool from a local source checkout with runnable code
  plus a professional document. English phrasings of the same ask count too.
- Revisiting or extending an earlier deep dive (new algorithm section, new demo stage).

This is a TEACHING artifact, not repo engineering: house-style rules from
repo-contribution skills (English-only comments, logger frameworks, module
registration) do NOT apply. Document and demo print output follow the
conversation language (Chinese for this user); teaching-demo comments may too.

## Procedure

1. **Anchor on the reader's existing material first.** If the deep dive
   accompanies a report the user already has, extract that report's relevant
   section (docx skill for .docx) and mirror its section structure: every
   report claim gets a "source-code landing point" (file::function + line
   range). Grep the source for each landing point BEFORE writing prose —
   never cite line numbers from memory.
2. **Read the repo's own agent docs before grepping** (AGENTS.md / CLAUDE.md
   / README): research codebases increasingly carry them, and they document
   architecture, invariants, and the file map in one read instead of twenty.
   Then inventory candidate modules with
   `grep -n "^def \\|^class " <files>` plus `wc -l` to budget reading; read
   only the core-algorithm functions end to end. Docstrings in maintained
   scientific code are often excellent — trust them for math, verify for API.
3. **Set up the runtime env before writing any code.** Probe existing conda
   envs first: loop `<env>/bin/python -c "import numpy, pandas, scipy"` (and
   the target library) over `~/miniforge3/envs/*`. Only if none fits, create
   a dedicated env with the core stack, then chase ModuleNotFoundError one
   import at a time — scientific libraries routinely need 3-5 extra packages
   the core stack doesn't pull. Invoke the env python by ABSOLUTE PATH, not
   `conda activate`.
4. **Write the demo before the doc.** Demo design rules (skeleton:
   `templates/demo_skeleton.py`):
   - Call internal functions, not the CLI — the whole point is exposing
     intermediate state at each pipeline stage.
   - One banner per stage; each stage prints, in order: the formula/rule
     being exercised → the source mapping (file::function, lines) → the
     measured numbers on this run's data.
   - Synthetic data carries ground truth the reader can check; end the demo
     with a truth-vs-measured accuracy table.
   - Seed the RNG deterministically; reuse the source's own seed constant
     where one exists (a nice touch the reader will recognize).
   - Where instructive, let one annotated failure mode occur on purpose
     (e.g. a single over-segmentation event) and label it a teaching point —
     it demonstrates the sensitivity parameter's role better than a perfect run.
5. **Design synthetic truth to respect the algorithm's assumptions.** Keep
   genuine events FOCAL (<= 20% of units) so robust-smoothing baselines still
   have neutral material to estimate from; a simulation where most units are
   events starves the baseline and makes correct code look wrong. If a
   printed metric moves the WRONG way, suspect simulation density first and
   the metric definition second — diagnose with a scaled-up standalone
   experiment before changing anything in the deliverable.
6. **Quantify bias-correction effects with covariate-binned profile range**, not
   raw Pearson correlation: bin units by the covariate (e.g. deciles), take
   each bin's mean, report max-min of that profile before vs after. A
   sub-noise-amplitude bias is invisible to single-point correlation
   (amplitude 0.04 in noise sd 0.12 correlates ~0 before AND after) while
   the binned profile moves clearly.
7. **Figures**: set `plt.rcParams["font.sans-serif"]` to a font confirmed via
   `fc-list :lang=zh` (this host has `Noto Sans CJK SC`) plus
   `axes.unicode_minus=False`, or every Chinese title renders as tofu boxes.
   ALWAYS `vision_analyze` the rendered PNG before delivering — font boxes,
   clipped labels, and misaligned overlays are invisible from code alone.
8. **Run, then write the doc.** The document cites measured numbers
   ("recovered 5/5 steps, max |Δ| 0.06") instead of theoretical ones, quotes
   verified line ranges, and includes a claims-to-source mapping table
   (report statement -> file::function + lines -> demo evidence). Include a
   reproduce section: exact env creation, install commands, run command.
   Note R-backed methods explicitly: `shutil.which("Rscript")` is not enough
   — confirm the package with `Rscript -e 'library(<pkg>)'` and install from
   the Bioconductor repo URL when missing; degrade gracefully (skip + print
   why) when R is unavailable.
9. **Verify the deliverable set before reporting.** Re-run the demo end to
   end (check exit code, not just a pipe tail); grep `run_output.txt` for
   every numeric claim made in the doc; spot-check every file:line citation;
   delete diagnostic scripts; strip dead scaffolding (`if False:` branches,
   `x if False else y` placeholders) from the delivered demo — they confuse
   readers of a teaching artifact. Print no metadata keys you have not
   confirmed exist (grep the source for the actual key first); a `?` in demo
   output means the claim behind it was never checked.
10. **After any claim correction, sweep every location that restates it.**
   Survey deliverables are typically GENERATED (a build script → spec →
   document), and one claim usually lives in a table row AND in body
   paragraphs AND in the generator spec. Fix the spec source, regenerate,
   then re-verify every location that carried the old claim — patching only
   the challenged cell lets the other locations silently reintroduce the
   error at the next regeneration. Also record the correction honestly in
   the deliverable's own verification/appendix table when it has one —
   documenting the catch strengthens the artifact's audit trail.

## Pitfalls

- Re-grep line-number citations after the last edit to any delivered file —
  a doc written against pre-patch line numbers ships wrong citations.
- A metric that fails to improve is information: ship the corrected
  understanding in the doc only after the standalone diagnosis experiment,
  and never print a before/after metric that moved the wrong way without an
  explanation attached.
- `meta.get('key', '?')`-style prints hide broken claims; resolve the real
  key by grepping the library source (`meta["` / `meta.get(`) first.
