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
