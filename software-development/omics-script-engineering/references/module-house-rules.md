# Module & script house rules (Omics repo)

Standing rules for `modules/<tool>/bin/` scripts and the analysis outputs
they produce. Keep these whole when splitting SKILL.md — they apply to
every script.

## Module global scope: wiring only (2026-11 mods.smk 定案)

The module-level scope of a `.smk` (after the standard config header)
allows exactly THREE things: (1) first-class config fields
(`indir/outdir/logdir/samples/ROOT_DIR` plain `.get` assignments);
(2) directive-derived names that `output:`/`log:`/`threads:` need because
directives cannot call functions — variable name = CONFIG KEY NAME (no
`_axis`-style abbreviations; what the JSON calls it, the code calls it);
(3) input functions that declare/concatenate input files. NO config-shape
assertions in the module (config correctness belongs to schema via run.py
and to node.py as the producer; the module validates INPUT FILES only,
via input directives + `_require`) and no helper/normalizer functions —
branch logic lives in run blocks and engine scripts, where a directive's
`x if cond else y` ternary is fine. Judgment call: a global scope holding
a non-input FUNCTION, an abbreviated alias, a config assertion, or a
config global referenced from a run block is违规. Live exemplar:
`modules/fiberseq/mods/mods.smk` (whole global scope is a config header +
4 derived names + 2 input functions; discriminant object read as
`region_axis = config.get("Params",{}).get("fiberseq_mods",{}).get("region_axis") or {}`
with `or {}` default-fallback instead of a raise).

## Parameters are per-rule (参数精确到 rule, 2026-11 定案)

Every config param hangs under the rule that consumes it:
`Params.<module>.<rule_name>.<key>`. Inside a genome/counter section the
rule sub-section sits at that level (`Params.<module>.<genome>.<rule>.<key>`);
nested param groups (`go_kegg.species` style) flatten to the leaf key under
the rule. NO module-level shared key feeds two rules and NO legacy-key
fallback exists — built-in code defaults (`or [...]`) are the only fallback.
Mechanism: `rule_param(section, rule_name, key, default)` in
`modules/common/common.smk` (every module smk already includes it); formats
expand `output:` from the SAME per-rule value at parse time (one parse-time
variable per rule, never one shared `_formats`). Exemplar:
`modules/DESeq2/polygenomes/DESeq2.smk` (`_rule_formats` + `fig_param`
delegating to `rule_param`).

Auditing a tree for violations: a key read by >= 2 rules that have
`run:`/`shell:` blocks is a violation — pure `*_result` aggregators that only
declare `input:` track outputs and do NOT count as consumers. Mask string
literals before matching variable names (path strings like `/analysis/...`
fake parameter references), and resolve module-level derived variables
through their source dict when tracing read sites. Schema validation falls
back to smart_cast for undeclared keys, so per-rule sub-sections pass without
a schema entry — still declare them in the module/workflow schema for
discoverability.

## Engine CLIs consume config-native shapes

Own engines (`bin/*.py`) take config's data shape directly (serialized
with `json.dumps` at the rule's run block): dict -> JSON object arg. Never
invent intermediate string formats (`gA:s1+s2,gB:s3`) — they force a
serializer in the module AND a parser in the engine (dict→str→dict
round-trip maintained twice). Live exemplar: `te_modification.py
--group-samples '{"youth":["s1"],...}'` (same shape as
`Params.fiberseq_mods.group_samples`); the removed `_group_samples_spec()`
string builder + `split(",")/split("+")` dissection is the counter-example.
When the engine CLI additionally accepts a FILE PATH for the same object
(inline JSON or JSON file), the CONFIG still carries the native dict and
the schema declares that single type — the path form is CLI-only; a str
in the config fails schema validation on sight.

## Output h5ad mirrors the DOWNSTREAM consumer contract

When a module's h5ad feeds an existing consumer chain (scanpy auto
annotation, pseudobulk), the deliverable mirrors the CONSUMED contract
exactly: same obs/var copied from the counts input file (which IS the
structural template; rows/cols stay in its file order), same layer keys
and dtypes (e.g. merged count contract: X = `layers["counts"]` = raw
counts float32), no analysis extras in the file. Contamination /
annotation info belongs in side tables and figures; embeddings and
provenance go to TSV/JSON — never extra layers/obsm/uns in the consumed
h5ad, or it is no longer a drop-in swap and the downstream re-edit
question returns. A post-hoc "make it look like the template" derivation
script is a stopgap; the contract belongs in the module's declared output.

- An annotation-type input (labels h5ad) is OPTIONAL with a self-derived
  fallback: labels given → they define the model's source classes; labels
  absent → the engine derives source classes itself (de-novo Leiden
  clustering of the counts — DecontX's label-free fallback), never
  require an artifact a regeneration loop would make circular. Shape:
  input function adds the optional file to its returned dict only when
  configured, the run block appends the flag conditionally, the CLI flag
  defaults to empty, and cache fingerprints skip empty paths while
  recording an `absent` marker (a bare skip would collide the labeled and
  label-free runs onto one stamp).

## Statistics + significance plotting come from the house scripts (vendored)

Two-group testing and significance plotting are DONE by the house
scripts under `src/common/statistics_plot/Python/` — `statistical_test.py`
(compare_groups: Shapiro/Levene auto-selection over t/welch/MW/wilcoxon),
`bar_significance.py` (p_to_star, fit_bracket_headroom,
draw_significance_bracket: black ∏ bracket scaffold, lw 1.2, bold star
label fontsize 12), and `boxplot.py` (plot_comparison: box + jittered
points + stars/p-value + effect size with interpretation + test name +
Mean/SD, consuming compare_groups' result dict). A module that needs any
of them VENDORS the files verbatim into its own `bin/` (modules.md
自包含 #0; exemplars: `modules/DESeq2/bin/te_subfamily_bar.py`,
`modules/sigtest/bin/`) and imports from there — it never hand-rolls a
parallel implementation. A hand-rolled copy drifts in style (thinner
lines, gray ticks, smaller stars) and the user rejects the look on
sight; algorithmic drift is worse. The module script keeps only what the
house scripts do NOT have: table pivoting/orchestration, multi-testing
correction (bh/bonferroni), per-feature figure sharding.

Vendoring caveats (both verified):
- statistics_plot originals may rely on env-injected imports (np /
seaborn / typing / logger used but never imported) — a byte-verbatim
  copy crashes at import. Keep the body verbatim, prepend the missing
  import header with an attribution comment. Vendoring boxplot.py adds
  a seaborn dependency — import-probe the module's SIF for seaborn
  before wiring the rule (sv.sif has it, fiberseq.sif does not).
- Known cosmetic defect of the house `boxplot.py::plot_comparison`: the
  per-group Mean/SD annotation boxes OVERLAP when the two groups' means
  are close (both boxes anchor near their group's median) — it is
  inherent to the vendored script, not a regression in your rendering
  call; note it when delivering, fix only inside the vendored copy if
  the user asks.

Figure TYPE follows the data granularity — this choice is made before
any styling:
- MANY data points per group (loci, cells, per-replicate values) ⇒
  DISTRIBUTION figure via `boxplot.py::plot_comparison`: with thousands
  of points the distribution IS the story, and a mean-bar rendering of
  the same data gets rejected on sight as hiding it.
- Aggregated counts/means per category (SV counts, peak-level values
  with no replicates) ⇒ grouped bars with `bar_significance.py`
  brackets.

Statistics flow ONE WAY: test once into the results table
(test_name/p_value/stars/effect_size per feature); figure renderers
consume table rows and NEVER re-run the test — a re-test inside a
multiprocessing render pool raises on skipped features (n<2) and kills
the whole batch. Renderers skip rows with test='skipped' and
reconstruct derived keys with the house thresholds (|effect| 0.2/0.5/
0.8 → negligible/small/medium/large, same as compare_groups).

## Output classification: by DATA, not by producing module

Postprocess products of a cross-module chain (split/top-N/bed derivation
consuming module B's result tables) go under the DIRECTORY OF THE DATA
THEY DERIVE FROM (e.g. `sigtest/<contrast>/`), not under the producing
module's own outdir — one contrast's table, figures, and derived objects
sit together so a reader never asks why module A's tree holds a contrast
directory. The producing module still owns the RULE and the engine
script; only the output ROOT changes (a directive-derived name like
`sigtest_outdir = config.get("sigtest_dir")`). Exemplar:
`fiberseq_analysis/sigtest/<contrast>.<level>/` holds significance tables
+ per-feature figures + significant_objects + top_loci, produced by two
different modules.

## Module README.md: exactly three sections

Every module dir (and C-form subtool dirs) carries a README.md (spec:
`modules/modules.md` §模块 README.md(强制)). Content is EXACTLY the
three sections, nothing more: (1) **模块输入输出与参数** — inputs
(config keys, file forms/format requirements), outputs (path/naming
patterns), a parameter table (config key ↔ engine CLI ↔ default ↔
description), and one direct engine-invocation example; (2) **算法原理
与生物学意义** — what is computed, key formulas/decision rules, how to
read the result (a pure wrapper may reduce this to tool purpose);
(3) **参考文献** — paper + DOI only when certain, software
homepage/docs links otherwise; never invent citations. Exemplar:
`modules/fiberbrowser/README.md`.

- Lean-doc rule: when the user names the sections to record, keep ONLY
  those — validation logs, version histories, and pixel-comparison
  appendices get cut on sight; extra material is noise, not thoroughness.
- A semantic encoding gets its MEANING recorded alongside the mechanics:
  a color→tier table without the biological significance (dark =
  high-confidence regulatory element, pale = borderline call) draws the
  follow-up "X 的生物学意义呢". Record what an encoding means in the
  domain at the same time as the mapping itself.

## Design discussions: halt edits, confirm shapes before code

When the user opens a design question ("讨论一下", "为什么这样设计",
proposing a parameter move or naming change), STOP any in-flight edit of
that area immediately and treat it as discussion: present concrete shapes
(config JSON snippet / CLI form) for approval before writing code. This
user iterates on DESIGN through correction — several rounds of "不对，
重来" are the normal path to the final shape, and each correction carries
a principle worth keeping (this session: template JSON = complete run
state so auto-filled keys stay visible with null/[] rather than being
deleted; knobs live with their CONSUMER module; discriminant objects for
mutually-exclusive routes, genome-isomorphic {default, options}; one
`formats` list absorbs plot on/off booleans — `[]` means no figure;
contrasts are semantically distinct and never merged into one output).
- When unsure which principle the user means, ask the ONE question that
  unblocks the shape — do not code a guess and defend it after.
- Standing design principles the user has already fixed (do not re-litigate):
  “统一” a key/name means a HARD rename with no deprecation entry and no
  read-back fallback — config regeneration is cheap and never changes
  existing results, so old projects are not a constraint; naming
  unification covers the CONFIG layer only, script-internal identifiers
  (function parameter names, variable names) are out of scope; parameters
  are per-rule (see 「Parameters are per-rule」).
- Successive mid-design clarifications ("…的意思是…", "…不用你管") are the
  shape CONVERGING, not fresh discussion. Once the user states a final
  constraint or asks whether the task is finished, the design is confirmed:
  implement end to end without further approval seeking — never leave a
  confirmed refactor parked behind another "待确认" gate.

## Working-directory discipline for big artifacts

NEVER copy pipeline-scale inputs (BAMs of tens of GB) into the Hermes
scratch dir to work around a bind/scope issue — the copy costs minutes
and fills the disk; prefer re-running the tool with a bind that covers
the original path in place. Scratch is for small fixtures and probe
scripts only; clean big accidental copies up immediately.

## Judgment-shape pitfalls the user will correct on sight

- A conditional input written `loci = <str> if cond else []` makes
  `input.loci[0]` index the STRING (first character `/` of an absolute
  path), not a list element — the engine receives `--loci /`. Always
  normalize to a list: `loci = [<str>] if cond else []`.
- NEVER declare an output a route structurally cannot fill: a BED writer
  whose feature-id regex only parses coordinate ids
  (`chrom:start-end|name`) yields a header-only file on a route whose
  features are names (TE subfamily/family). Declare it empty on that
  route (`sig_bed = ([] if te_axis else [path])`), make the engine flag
  OPTIONAL (`--out-bed` default None, log "BED skipped"), and sweep node.py
  registration AND the live raw.json outfiles in the same change — a
  permanently empty deliverable invites "what does this file mean", and
  removing it later costs three coordinated edits.
- After reworking a rule's params block, grep the run block for every
  `params.<name>` reference and check each has a declaration — a renamed
  block that drops one key dies at run time with
  `'Params' object has no attribute '<name>'`, far past dry-run.
- When an output DECLARATION changes shape (single file -> done-marker +
  subdir), sweep the LIVE materialized raw.json's outfiles list too —
  stale entries there surface as `Missing input files for rule all`
  naming paths no rule produces anymore.

## Logging

- Call `setup_logger(name, ..., stream=sys.stdout)` directly (copied
  verbatim from `src/common/util/LogUtil.py`, attribution comment). Never
  wrap it in a local shim (`_stdout_logger`, `_get_logger`) — wrappers get
  reverted on sight; the `stream=` parameter is the mechanism.

## Self-containment

- A module's `bin/` tree must run with NO repo on PYTHONPATH: no `sys.path`
  injection, no `from src.common...` import, no cross-module imports.
  Third-party packages are fine.
- Shared helpers live in ONE module-private file (`bin/_<name>.py`) that
  sibling scripts plain-import (`from _<name> import ...` — the script's
  own dir is on sys.path when run as a file). Every copied function keeps
  an attribution comment naming its source.
- When converging a legacy dir, converge the WHOLE dir in one pass and
  verify by copying the `modules/<tool>/` tree to a temp location, running
  each script there, and byte-diffing outputs against the pre-change
  versions.

## Output evidence figures

- Every headline claim an analysis reports (best match, group difference,
  level-of-proof) needs a figure showing its EVIDENCE (match/similarity
  bars, pairwise-cosine heatmap) — not just intermediate quantities — and
  the module must PRODUCE it: plot step in the script, outputs wired
  through the `.smk` output list, node.py / report / README updated,
  replayed on real data. A figure rendered outside the flow vanishes on
  the next rerun and the gap returns.
- Reconcile a module's design-doc figure list against what the code
  actually emits: a figure named at design time and never implemented is
  the flow's bug — implement it, do not paper over it with an ad-hoc plot.
- Before wiring ANY new figure consumer (region plots, per-feature
  panels, report images) into the pipeline, render ONE real sample by
  hand and show it for approval — the user judges on the look and has
  rejected otherwise-correct integrations as "丑" (ugly) after they were
  fully wired. A hand-rendered sample costs minutes; unwiring a rejected
  module costs a coordinated sweep of smk/node.py/config.
