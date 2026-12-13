# Documentation-only edits (Omics README / docs)

README rewrites, wording fixes, and section renames in the Omics repo are
text work, not engineering — budget one full read of the target file plus
one patch, then stop. This budget covers the WHOLE task: no multi-command
discovery sweeps (source greps, config dumps, directory listings) before
the edit either — wording changes rarely depend on them, and the user pays
for every speculative tool call. Read the WHOLE document before editing: it usually
answers its own factual questions (the 计划 checklist records which
workflows support which features; existing section bodies carry the CLI
examples worth reusing). Treat a fact the user states or corrects mid-task
as ground truth and patch it in directly — never spend a tool-call sweep
grepping source/config to re-derive what the user just said or the document
already records; a re-verification sweep on a wording job burns the user's
tokens and time for zero accuracy gain. That budget does NOT apply to
ADDING a normative/convention section to `modules/modules.md` or
`subworkflow/subworkflow.md`: grep the tree for how real modules and
subworkflows implement each rule before legislating it, and verify every
file cited as the reference implementation actually exhibits the pattern
— a convention doc that legislates fiction gets quoted back as binding in
every future audit.

House style for feature lists (e.g. 优点 sections): short
capability-oriented bold titles, one-to-three sentence bodies, a CLI
example only where it carries weight, and feature-support claims that
match the 计划 section's status. When the user finds a README unattractive
(不够吸引人), the engagement shape is: a hero one-liner + status badges
(workflow/module counts) + TOC + capability-grouped feature table + a
highlights section, and move deep dives out to `docs/` with links —
surface capability, link depth; the same shape mirrors in README_EN.md
with parallel section order.

The wording budget above does NOT apply to the one README shape that
genuinely needs source grounding: documenting an entry point (a `run*.py`
section). There the script's argparse block IS the parameter spec — read the
entry-point source first and derive every flag, default, and mode from it,
never reconstruct the interface from memory or a sibling README's prose.
Verify each example command against the repo before reporting: rule names
must exist (`grep '^rule <name>' modules/<m>/**/*.smk`), and file targets
must match the rule's declared `output:` basenames — a plausible filename
invented from general tool familiarity instead of that rule's outputs is
the standard failure. A structural addition lands in BOTH README.md and
README_EN.md in the same change (parallel section order, existing prose
untouched); the top TOC lists only `##`-level headings, so a `###`
subsection needs no TOC entry.

Paper-derived README content (a module implementing a published method)
gets the same source grounding. The 算法原理 chapter CLOSES with a 生物学
意义 subsection: the modules.md four-chapter outline omits it, but the
named 参照实现 carries it as the chapter's last subsection and its absence
is a defect — when a spec is silent on a doc element, the named reference
implementation is the convention (specs lag their own exemplars). Its
content is the biological question the module's measurements answer: what
process the quantities track, why the assay's granularity (single-molecule
readout, pulse label, time course) is required to see it, and how the
outputs map onto that process — cross-reference the 结果解读 chapter for
reading instructions instead of restating them. Verify every biological
caption and every "论文值" (paper-value) parameter claim against the source
paper's RESULTS/METHODS text, not the abstract alone: abstracts state
effect directions tersely and the results qualify them (a bound-site vs
matched-control comparison can point the opposite way from the headline
claim). This verification is exempt from the one-read-one-patch wording
budget, like entry-point docs — the paper is the spec. When it shows an
EXISTING claim contradicts the paper, apply the same flag-don't-fix gate as
for misleading figure elements: report the contradiction with the paper's
sentence plus its statistics and a proposed replacement wording, and wait
for the user to settle the 口径 — conclusion wording is theirs to align.

Figure-reading chapters (「图像结构与元件含义」/ 看图要点) and any
"what does this figure/result show" answer are grounded in the PLOT CODE,
never in the rendered figure — pixels cannot reveal which element is
degenerate or folded, and a vision pass will describe a degenerate boxplot
as a distribution with error bars. Check the plotting function for three
known shapes before describing an element: (1) a boxplot whose per-group
input is a single summary value — it renders as a box but carries no
distribution, document it as a positioning marker and route spread-reading
to the table's SD/quantile column; (2) an absolute-value x fold
(`x=|slot|`-style) overlaying two series' points at one x; (3) axis-label
parentheticals contradicting actual semantics (a "(0 = ...)" note when no
0 category is plotted) — quote the label and state the real semantics. A misleading element gets noted as a 误读点 in the reading chapter, not silently fixed in the figure code — a docs ask never authorizes a figure code change; flag it and wait for the user to request the fix. When the user then requests the fix, it is a paired change with four steps. (1) Fix the plot code under modules.md's drawing rule: distribution statistics are computed in a dedicated build function and consumed precomputed (e.g. `bxp` stat rows), never fed raw into a plotting function; a folded absolute-x series becomes separate labeled per-direction lines with a legend; a lying axis label is rewritten to the real semantics. (2) Rewrite the reading chapter's element table and 看图要点 for the NEW figure in the same change — a stale 误读点 note about the fixed element becomes a lie in the other direction. (3) Regenerate only the affected module outputs by replaying the stored receipt scripts (they are the replayable entry), after taking an md5 baseline of every output file: the figure files MUST change and every statistics table MUST stay byte-identical — a changed TSV means the figure-only fix leaked into the computation and needs investigating before delivery. (4) Report the exact regenerated file list. 看图要点
fence the misreading surfaces, not just the happy path: pooled statistics
never license per-unit conclusions (name the per-unit table to consult),
mean-median divergence means a long tail the figure hides, and a panel
trend that inverts the classic expectation (e.g. a phasing-decay panel
whose SD falls with distance under a k-th-nearest slot assignment) gets
magnitude-only reading, never directional biology. Interpretation answers
follow the same three layers: what the visual shows → what the statistic
operationally is (pooled vs per-unit, window truncation, selection) → what
it does not license.

A README section documenting TOOL BEHAVIOR (detectable size ranges, hard
cutoffs, version-dependent defaults) is measured, not paraphrased: run
the analysis in the module's OWN deployed container (`apptainer exec
--bind <data root> <sif>`; SIF paths live in the config's env map under
the Database env tree, not in the repo), against the project's real
delivered outputs, and land a measured-vs-official comparison table in
the chapter the user names (official range + observed min/median/max
per type in ONE table; records without a length field, e.g. BND, get a
row with em-dashes, never a fake 0). State the interpretive rule the
numbers imply (an official range is the effective window, not a cutoff;
downstream length filters are the consumer's responsibility — name the
project's actual threshold when one exists). A chapter number the user
gives ("第二章") means that H2 heading's own section: the table lands as
a new `###` subsection inside it, and the one-read-one-patch wording
budget still applies to the prose around the table — the measurement
calls are exempt.
