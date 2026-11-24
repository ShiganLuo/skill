---
name: tech-design-doc
description: Use when writing or revising a design proposal for review.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [design-doc, proposal, review, documentation]
    category: software-development
    related_skills: [omics-script-engineering, requesting-code-review]
---

# Tech Design Docs

Author and revise technical design proposals (docs/ in the user's repos)
that the user reviews and approves before any code is changed.

## When to Use

- Writing a design proposal / improvement-plan doc that the user will
  review and approve before implementation.
- Revising a proposal per review feedback: a feature rejected, a section
  called hard to understand, or naming/detail complaints.
- NOT for making the code change itself, and not for answering design
  questions in chat without a doc deliverable.

## Procedure

1. Header: status (草案/待审核), one-paragraph problem statement, and an
   explicit "no code changed until approved" note.
2. 总体设计目标 FIRST, before any 现状: the single objective function
   (what is minimized/maximized), then lexicographic layers — objective /
   hard constraints (must hold, not optimized) / proxy indicators (only
   when the objective is hard to observe) / non-goals. Problem list and
   phase plan are then ORDERED BY expected contribution to this goal, and
   every later section is judged against it.
3. 现状梳理 with code facts (file:line references) — ground every claim in
   the actual code, never in memory of it; 现状 describes the CURRENT
   state (already-applied fixes move to a "completed prework" subsection),
   never the state the doc was first drafted against.
4. 问题分析 as a numbered table (P1..Pn: 问题 / 对目标的影响 / 状态);
   later sections fix problems BY NUMBER so the reader can trace each
   design item to a problem.
5. 候选方案: a 方案总览 table first (one line per option + cost + status),
   then one option per axis (e.g. host-aware / data-aware / failure
   fallback / long-term loop), combinable; each = numbered implementation
   items with code sketches and the exact files touched.
6. 对比表 → 分阶段落地路线 (per-stage STATUS and acceptance criteria in
   the same table) → 涉及文件表 → 效果评判 placed so goal and acceptance
   criteria stay adjacent in reading order.
7. Appendices: 已决事项 table (resolution + reason), 变更记录 (dated
   进展 N entries — the changelog lives HERE, never stacked on top of the
   doc), 涉及文件 with commit status. 待审问题 holds ONLY undecided
   items; a decided item merges into the plan body as a plain design fact
   with no "(已定)" audit markers left in body text.
8. Review feedback edits the DOC, not just the chat. "不好理解" means
   rewrite the section expanded and structured (numbered sub-sections with
   helper signature, metric definition table, formula + parameter table,
   config schema, call-site example, boundary table, validation criteria)
   — a verbal explanation alone is not the deliverable. "不直观" about
   the whole doc means restructure per steps 2–7, not append explanations.

## Standing rules

- **Self-explanatory identifiers**: never cryptic abbreviations (`ref`,
  `exp`, `min`, `cap`) in formulas or config keys — spell out
  (`ref_input_size`, `growth_exp`, `min_mem_mb`, `max_mem_mb`). Renaming a
  variable means grepping the WHOLE doc (routes, file tables, open
  questions) for the old name; stale names in cross-references read as
  two different designs.
- **Every formula gets a parameter table (name / meaning / example value)
  and a worked numeric example** spanning 2-3 orders of magnitude, showing
  the baseline point and where each clamp engages.
- **Boundary behavior table, decided up front** (missing input, partial
  config, invalid params, overflow vs budget, retry interaction) — before
  implementation, so implementers don't improvise.
- **Backward compatibility is a stated MECHANISM, not a claim**: name the
  concrete anchor (e.g. baseline point = existing hand-tuned value; no-arg
  calls behave exactly as before) that makes old behavior provably intact.
- **Design taste — never propose solutions that require enumerating
  deployment targets** (per-host config overlays, per-server profiles):
  the user will not enumerate every machine. Prefer automatic detection +
  clamping/caps that hold on any host.
- **A rejected feature is deleted from the plan** and recorded as one
  进展 N(date):X 否决——原因 entry in the appendix changelog; never leave
  the item in place with caveats, and never stack progress notes at the
  top of the doc — they bury the design and make it unreadable.
- Sub-section numbering (B.1..B.7) keeps a large option scannable; keep the
  option comparison table and phase plan referencing the same names.
- **Mechanistic formulas only**: parameters must carry mechanism (fixed
  overhead + data-dependent term), never a fitted magic exponent — an
  exponent without a physical story persuades no one. Declare the formula
  shape a replaceable implementation detail (one helper; swappable for
  lookup/affine fit once measured data exists).
- **Classify per rule/subcommand, never per tool name** — subcommands of
  one tool differ (one accumulates, another streams; one stage grows with
  input, a sibling is constant). Tool-level tables mislead.
- **Baseline-anchored parameters need a determination recipe from real
  data**: scan historical run configs for actual input sizes and report
  the distribution; workloads spanning orders of magnitude have NO global
  anchor — go per rule (anchor = the input scale at which the hand-tuned
  value was validated; tuning data > historical median > first dataset).
- **Pilot where the mechanism bites**: pilot targets must be ones the
  design actually changes, plus one negative control where it should be a
  no-op — a pilot that passes only on no-op targets proves nothing.
- **State the effect channel**: a knob like a declared resource acts on
  scheduler packing, not on process memory — evaluate it on the channel it
  acts through; claims of the other kind are wrong by construction.
- **Every magic number** (headroom fractions, caps, safety factors) is
  either justified against the objective or explicitly marked provisional
  with the data that will replace it; a practical proxy standing in for
  the true quantity (e.g. input bytes for critical-path weight) is
  declared a v1 approximation with its failure mode and upgrade path.
- **Evaluation**: baseline with OLD code BEFORE changes land (if code
  already landed uncommitted: `git stash` → baseline → `git stash pop`);
  declare per-phase expected effect sizes (robustness/precision stages
  show value in constraint columns, not the headline metric); require ≥3
  repeats when noise plausibly exceeds the effect size. Full patterns:
  references/evaluation-and-calibration.md.