---
name: algorithm-source-deepdive
description: Use when explaining library algorithms from source code.
version: 1.1.0
author: Nous Research
license: MIT
metadata:
  hermes:
    tags: [source-code, documentation, algorithm-analysis, demo]
    category: software-development
---

# Algorithm Source Deep-Dive

## When to Use

- The user asks to understand/explain a library or algorithm through its
  source code (e.g. "I have the repo, help me understand it via code").
- The user wants a technical deep-dive document derived from an existing
  report, grounded in source citations.
- An algorithm explanation is challenged as unconvincing and needs empirical
  evidence from real data.

Not for: quick API usage questions (answer directly), or code review of the
user's own code (see requesting-code-review).

## Standing rules

- Write all user-facing prose (docs, demo output, figure labels) in Chinese;
  keep code identifiers, file paths, and CLI flags in English. The user reads
  and reviews in Chinese.
- Never let the demo merely "look right": plant ground truth (true copy
  numbers, true breakpoints, known parameter values) in the synthetic data and
  score every pipeline stage against it in the run output.
- Cite source as `file.py::func` + line numbers, then RE-VERIFY every line
  number against the checked-out tree before publishing — a doc citing drifted
  line numbers is worse than one citing none. Add a "line numbers rot"
  caveat when the doc may outlive the checkout.
- If the user finds an explanation unconvincing, do not re-argue from theory.
  Derive a discriminating prediction that only one of the competing models
  makes, find real data on disk, and run the test — one number that only one
  model predicts beats any paragraph of reasoning.
- Pick evaluation metrics that measure the raw effect, not residuals after
  fitting out the effect's own shape — a residual-after-regression metric
  reads ~0 both before and after the correction and proves nothing (score bias
  correction by covariate-decile group-mean range, not by correlation of
  fit-residuals with the fitted curve).

## Procedure

1. **Anchor to the request doc.** If the explanation must align with an
   existing document, read its outline first (docx: `docx_read.py
   --structure`), then extract only the relevant section text, and plan a
   closing table: report claim ↔ source location ↔ demo evidence.
2. **Map the source tree before reading.** `wc -l` the candidate modules and
   `grep -n "^def \\|^class "` for a function inventory; check repo
   AGENTS.md/CLAUDE.md for invariants; then read the core algorithm files
   fully. Note default parameter values as you go — the doc needs a params
   quick-reference table.
3. **Standalone env for the demo.** Create a dedicated conda env; run the
   demo's imports first and install missing deps as they surface (expect 2-3
   rounds). Record the working dep list in the skill reference for the
   library, if one exists.
4. **Write the demo as one staged script**: simulate synthetic input with
   planted truth → call library internals directly via import (not subprocess)
   → print each stage's intermediate result alongside the source function it
   exercises → end with an accuracy scorecard vs ground truth. Fix the RNG
   seed so runs are reproducible.
5. **Tune the simulation until corrections demonstrably work** — see pitfalls
   (neutral-bin majority, metric choice).
6. **Write the doc**, sectioned by pipeline stage: formula ↔ code excerpt ↔
   line anchors per stage; a worked numeric example per formula (values from
   the actual run); a cross-check table tying the source document's claims to
   source locations and demo results; an explicit "not demonstrated + how to"
   extensions section.
7. **Verify before delivering**: run the demo end-to-end clean, then
   programmatically check the doc's numeric claims against the run output
   (grep for each cited number, PASS/FAIL), and vision-check rendered figures
   for broken glyphs.

## Pitfalls

- Keep the majority of simulated units neutral. Sliding-window bias
  corrections (rolling median along a covariate) need a neutral majority per
  window to estimate the bias curve — a simulation dominated by events makes
  the correction "correct away" real signal and the metric worsens.
- Weak bias + strong noise makes single-point correlation insensitive; bin the
  covariate and compare group means before/after instead.
- matplotlib CJK: set `font.sans-serif = ["Noto Sans CJK SC", ...]` and
  `axes.unicode_minus = False` before creating figures, then inspect the saved
  PNG for tofu boxes before delivering.
- When printing library tuning metadata (grid-search results, clustering
  columns), probe the actual key/column names in a scratch run first — assumed
  key names fail at demo time.

## References

- `references/cnvkit-source-map.md` — CNVkit-specific depth: working conda env
  recipe for running cnvlib from a source checkout, file→algorithm source map,
  demo tuning notes, BAF-channel extension plan, and the empirical evidence
  digest for why the depth model is multiplicative.
