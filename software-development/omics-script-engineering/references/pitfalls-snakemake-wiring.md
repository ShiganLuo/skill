# Snakemake 规则语义与模块接线

Trigger: writing/editing .smk rules, module includes, node.py registration, IO lambdas.

- **Adding an option to an existing module touches four layers in ONE**
  change**: the engine's argparse in `modules/<m>/bin/<script>.py`, the
  rule's params + cmd assembly in `<m>.smk`, the defaults block in
  `<m>.json`, and the property in `<m>.schema.json` — a flag wired into
  only the script never reaches pipeline-generated runs. New options must
  be  opt-in (no flag = unchanged output and filenames), so existing
  results and tests keep their meaning.

- **A rule-template CONVENTION change in `modules.md` is quoted
  normatively in a scattered set of places** — modules.md's 标准模板 +
  要点 list + auxiliary code blocks (多命令序列 / Python+shell 混合) +
  标准形态 prose, plus the skill's `templates/module_skeleton.smk`,
  `references/module-spec-compliance-checklist.md`, and example snippets
  in unrelated references (scanpy/scRNAseq/deeptools notes). Sync them
  ALL in one pass and grep the OLD marker string across both the repo doc
  tree and the skill dir before reporting done — a surviving quote in one
  auxiliary snippet turns the next compliance audit against
  otherwise-correct code. (The convention this replaced: receipt `.sh`
  success echo → `start_ts = time.time()` before `try:` + `finally`
  logging `finished at {end} (elapsed {n}s)` mirrored to the Start line,
  success-agnostic wording because failure runs also pass through
  `finally`.)

- **Snakemake IO**: declare every consumed file via ONE input function +
  `unpack()` so existence is validated at DAG build (optional refs join
  the dict only when configured; read back with `getattr(input, name,
  "")`; never wrap a required string in a 1-element list and `[0]` it).
  `run:` uses only input/params/wildcards/output/log — config enters via
  `params`, read at point of use with its FULL config path inline
  (`config.get("Params",{}).get("<module>",{}).get(...)`); the chain is
  written OUT at every read site — never factored into a dispatch helper
  (`rule_param(rule, key, default)` and kindred wrappers get rejected on
  sight) or a section-alias read shortcut (`_mi = config.get("Params",
  {}).get("mimseq")` reused for keys; module-scope globals may alias config
  first-level fields ONLY), and a bulk refactor whose sweep introduced such
  helpers must be redone as literal chains; conditional
  inputs are always LISTS (`[<str>] if cond else []`, never a bare
  string) so `input.x[0]` is element access; the module's global scope
  holds only the config header, directive-derived names (variable name =
  config key name), and input functions — no helper functions, no
  config-shape assertions (schema via run.py and node.py own config
  correctness; the module validates INPUT FILES only). Full ruleset:
  `references/module-house-rules.md` (wiring-only global scope, engine
  CLIs consume config-native JSON shapes, vendored statistics/plotting
  house scripts, output classification by DATA). Spec: `modules/modules.md`
  §输入文件校验与 run 块规范 + §模块全局区.

- **Cache + Snakemake outputs**: long-running scripts cache on
  input-unchanged (fingerprint stamps: content hash + all output-affecting
  params; cache the expensive external-tool step; `--force-rerun` default
  off; flag in the run config JSON). NEVER declare `directory()` outputs:
  Snakemake force-removes the whole dir before every job rerun
  (IOFile.remove passes remove_non_empty_dir=True for is_directory),
  wiping caches and artifacts — track a marker file (`mei/mei.done`,
  touched after success) or an explicit file list. Declared FILE outputs
  are deleted before a rerun job executes too (the previous deliverable
  is gone at job start), so a stamp cache gated on output-existence never
  hits under `--forcerun` and silently recomputes the expensive step: the
  stamp sidecar (NOT a declared output, so it survives) must carry the
  computed payload itself (fingerprint + rows/summary) and REPLAY the
  declared outputs on hit; a fingerprint-only stamp without the payload
  reads as a miss, never a hit. Spec:
  `modules/modules.md` §输出声明.

- Pipeline-internal interfaces take ONE input form — the canonical data
  structure (user rule: "代码不要有不必要的输入冗余写法,这是面对流程的,不是面对用户").
  node.py → subworkflow → module .smk → bin script is not a user surface:
  no polymorphic spec parsing (preset name OR file path OR inline JSON OR
  wrapper dict), no alias/shorthand fallbacks — the flow hands the real
  structure (e.g. a bucket-definition list), the callee accepts exactly
  that (a single JSON transport form on the CLI is fine; three tolerant
  parse paths are not). Convenience layers belong where users actually
  type: run.py CLI and the config templates. Companion rule for DEFAULTS:
  every config field carries a CONCRETE default value (like
  `min_len: 100`), never `""`/`[]` standing in for "auto" (user:
  "字段没有对应默认值") — when the real default is derived at generation (a
  species vocabulary from genome.default), the declared default is the
  generic concrete value and node.py REWRITES it at config generation,
  with the customization point in node.py's map, not in per-run config.
  Schema entries declare each field with `type`/`required`/`default` (plus
  `description` for non-obvious fields), the default matching the module
  json.

- Data-derived parameter updates go through the repo's FIXED tool, never
  hand-applied by the agent (reproducibility is the point): fix the tool's
  calculation bugs first so it computes correctly, then let IT write the
  values (e.g. `src/common/util/calibrate_resources.py --apply`, guardrails
  p90×1.3, ±30% per-update damping, n≥3, rounding, no-op skip), and keep
  its audit tables outside the repo tree (default under the run's outdir).
  Workflow, units and rule-name mapping pitfalls:
  `references/benchmark-resource-calibration.md`.

- Snakemake requires the SAME wildcard set in every output/log/benchmark path of a rule: a per-sample rule with `{sample_id}` in outputs needs it in `log:` too, or the whole workflow dies at parse with RuleException. Group-level rules must reference NO wildcards anywhere — an f-string touching `wildcards.sample_id` in a wildcard-free rule (the receipt filename is the usual carrier) raises AttributeError at runtime (test rule bodies with a minimal Snakefile when unsure). Such a bug sits LATENT in shared module rules until the first run that actually schedules them (outputs previously supplied via config), so a config change can "break" a rule that has always been broken — when it fires, check a sibling variant of the same module for the correct wildcard before inventing one. Bare `None` in `input:` is parse-fatal for the WHOLE snakefile even when the rule is never requested ("Input and output files have to be specified as strings"); `""` is accepted at parse but dies at job build ("use an empty list instead"). So optional reference inputs use `lambda wildcards: config.get(...) or []` — the named access `input.x` then resolves to `[]` (falsy), enabling `if input.x: cmd += [...]` conditionals in the run block; required ones use the `_require` lambda.

- A single REQUIRED input file resolves to the bare STRING — return it
  unwrapped from the input function and use `str(input.<name>)` in the run
  block; wrapping it in a one-element list plus `input.<name>[0]` indexing
  is superfluous indirection the user will call out (多余/多此一举).
  List wrapping is ONLY for optional inputs, where the absent case must be
  `[]` for the `if input.x:` test. Never index a string-returning input:
  `input.<name>[0]` yields the first CHARACTER, not the path, and the
  mangled path only fails at execution.

- Redundant default tails on config-chain reads: `...get("k", {}) or {}`
  (or `or []` after a defaulted `.get`) is 多此一举 — the `.get` default
  already covers the absent key; the `or` tail only rescues explicit
  `null`, which the chain's own unguarded upper levels
  (`config.get("Params", {}).get("x", {})`) crash on anyway, so a
  leaf-level defense is self-contradictory. When inlining an old helper
  body (fig_param/fig_families-style) into a literal chain, strip these
  tails instead of carrying them over. Keep `or` ONLY where it is the
  SOLE default mechanism (`config.get(k) or []` normalizing an optional
  input to `[]` for `if input.x:`) — there falsy values legitimately
  normalize.

- Generated shell wrappers must propagate failure: one command per line
  under `set -e` — a failing command that is the LEFT side of `&&` is exempt
  from `set -e`, so `tool ... && convert ...` skips the rest and still exits
  0. Do not end with a success `echo` (or capture the tool's exit code and
  re-exit); otherwise the workflow reports only "Missing output files" and
  the real error hides in the rule log.

- The wrapper-script boilerplate (`#!/usr/bin/env bash`, `set -euo pipefail`,
  trailing completion echo) belongs ONLY to generated `.sh` writers. A run
  block that writes a DATA file (JSON config, TSV) must write just the
  payload: the boilerplate pasted around a `json.dump` prefixes the file
  with non-JSON text, and every consumer's `json.load` then dies at
  `Expecting value: line 1 column 1 (char 0)` in a DIFFERENT rule than the
  one that wrote it. The boilerplate exists repo-wide in legitimate .sh
  writers, so one paste means sibling data writers carry it too — grep for
  the header/echo pair beside every `json.dump`/TSV write when fixing.

- Snakemake evaluates `input:` and `params:` expressions at parse time, even
  for rules nobody requests — wrap required-file lookups in input functions
  (`lambda wildcards: _require(...)`) so optional rules can't crash a parse
  that should succeed, and raise the "set JSON key X" error only when the
  rule actually enters the DAG.

- Only `input:` may be a FUNCTION in a rule — `output:` must be parse-time
  strings or lists of strings (`Only input files can be specified as
  functions`); do not assert output/lambda semantics from memory, the
  error text is authoritative. For config-driven variable outputs (e.g.
  plot formats from `Params.*`), expand the concrete list at PARSE time
  (list comprehension over the config value; `expand()` itself raises
  `WildcardError` because it tries to fill EVERY placeholder including rule
  wildcards; string concatenation keeps
  `{wildcard}` placeholders literal — f-strings need `{{wildcard}}`), and
  feed the SAME list to `params` so the run block emits exactly the
  declared set. Named list entries (`plot = [ ... ]`) are legal output
  shapes. Diagnostic tie-break: "Input and output files have to be
  specified as strings or lists of strings" on a rule with no function
  means some input resolved to None (a null config key passed through
  bare) — check inputs before suspecting the output block.

- params values are WILDCARD-SCANNED: any free-text config value placed
  directly in `params:` — group names carrying mathtext braces
  (`TLSCS$_{pub}$`), inline JSON, paths containing `{}` — triggers
  `WildcardError ... Wildcards in params cannot be determined from output
  files` at DAG build (the quoted token in the error, e.g. `'pub'`, is the
  parsed placeholder name — look for THAT substring in your config
  values). The remedy is snakemake's own prescribed one: wrap every
  free-text params value in `lambda wildcards: <value>`; params functions
  are not wildcard-expanded. Wrap the whole free-text set in one change
  (group/sample names, JSON-shaped dicts, column orders, paths), not just
  the value that happened to trip —  numeric params are safe bare.

- Editing a module's external bin engine does NOT invalidate existing
  outputs: `--rerun-triggers code` checks the RULE body, not the script
  the run block invokes, and mtime sees no new input — a re-run after an
  engine fix reports "nothing to be done" and serves the stale figure.
  Regenerate with `--forcerun <rule>` (run.py form) or by deleting one
  target output to trip the mtime trigger; do the same for run_module
  standalone runs (pass `--snakemake-args --forcerun <rule>` or delete
  the target).

- Adding a config-driven rule to a module touches FOUR config surfaces,
  and a dry-run harness misses two of them: the rule `.smk`, the runtime
  `config/<Workflow>.json`, the module defaults doc
  `modules/<m>/<m>.json`, and the module's flat
  `modules/<m>/<m>.schema.json` (the binding one — `SchemaValidator`
  validates module json against it; the workflow-level schema often
  leaves `Params` unconstrained by design). A knob the USER tunes adds two
  more — the top-level `config/<Wf>.schema.json` entry and the module
  README parameter table/example (five-layer sync rule and the
  visible-knob/default semantics: `references/pitfalls-config-schema.md`). Hand-built scratch configs
  bypass the module pair, so they lag silently until the next real run —
  audit all four with `SchemaValidator().load(<module>.schema.json)`
  .validate(json.load(<module>.json))` before reporting done. **Deleting a
  rule is the MIRROR sweep plus node.py**: grep the repo for the rule name
  AND its output tokens (`_<step>.h5ad`, `_<step>.tsv`, receipt prefixes)
  before editing, then clean every hit — the module `.smk`, the workflow
  `config/<Workflow>.json` resources entry, the workflow
  `<Workflow>.schema.json` resources entry, node.py outfiles registration,
  and doc examples in `modules/modules.md` that quote the deleted outputs.
  A node.py outfiles entry for a deleted output registers a target no rule
  can produce, and it fails only under the config gate that enables it —
  invisible to the default test run.

- Re-pointing a consumer rule's input to a different upstream artifact is a
  DATA-CONTRACT change, not a path change: grep the consumer script for what
  it requires (integer `layers['counts']` vs normalized X, `obs` annotation
  columns like `cell_type`/`sample_id`, the `raw` slot) and grep the NEW
  producer for where it preserves each one (e.g. an auto/QC pipeline that
  stashes `layers['counts'] = X.copy()` before normalizing) — a normalized
  or annotation-less upstream makes the consumer aggregate garbage or
  refuse to run only at real-data time, long after the dry-run went green.
  Same sweep INSIDE one script when a stage REWRITES the object shape (a
  rebuilt AnnData without `.raw`, a dropped layer): grep the whole script
  for every consumer of the lost attribute and align them to the new shape
  (or keep a shape-preserving fallback like "raw if raw is not None else
  X") — the crash otherwise lands in a stage AFTER the rewrite and reads
  as a separate bug.

- An alternate-mode rule that reuses an existing rule's output LAYOUT (a
  per-pair batch writing the same `<outdir>/<sid>/<sid>.cnr` as the pooled
  batch) must be gated MUTUALLY EXCLUSIVELY at parse time — each rule's
  `output:` collapses to `[]` when its mode is off
  (`expand(...) if not <mode_active> else []`), or the DAG grows two
  producers for one file. When the mode narrows the sample set (paired
  mode calls only the tumors; a matched normal carries no CNVkit
  deliverable), node.py's outfiles registration AND the module's
  `<module>_result` panel must narrow with the SAME derivation from the
  SAME config key — registering all samples in paired mode makes the DAG
  request outputs the mode's input function raises on. Normalize config
  shapes at the module boundary: node.py-derived designs arrive as a list
  of records (`[{"control":..., "experimental":...}]`); convert to the
  `{tumor: normal}` map the rules consume with a comprehension —
  `dict(<list of dicts>)` is a TypeError. Name the mode rule for its
  SEMANTIC (`cnvkit_paired`, parallel to `cnvkit_reference`/
  `cnvkit_batch`/`cnvkit_result`), never after the tool's subcommand when
  granularity differs — a per-pair rule is not a batch, and the misnomer
  gets renamed.

- Cross-field config consistency is the subworkflow's node.py registration
  job (`run<Workflow>()`), not something each module guesses: derive
  dependent settings from the primary experiment-design key (e.g.
  quantification_method -> search engine + fixed modifications; tmt gets
  label mods, lfq/dia do not), let an explicit config value win over the
  default, and hard-correct impossible combinations (DDA engine on DIA
  spectra) with a printed notice before writing raw.json. A silent mismatch
  costs hours of compute before it surfaces as zero identifications.
  Model an undecided default as an `auto` enum that node.py RESOLVES from
  the design and WRITES BACK to raw.json (cnvkit mode: auto -> paired when
  the design pairs carry matched normals, else pooled when control_samples
  exist, else flat), so the module gates on a concrete value and the
  recorded config states what actually ran; raise ValueError on impossible
  explicit combos (paired with no design pairs, pooled with no
  control_samples), and when the resolved mode makes a sibling key
  meaningless (paired mode ignores the normal panel), CLEAR that key in
  raw.json instead of letting both semantics coexist.

- Changing a `run<Workflow>()` signature means sweeping the
  `WORKFLOW_DISPATCH` lambdas in run.py in the SAME edit — they are the only
  production call sites, and a verification harness that calls the
  registration function directly never touches them. One real runner
 invocation (`run.py --test <wf>` or a `--dry-run` against a real meta) is
 the gate that catches the mismatch; a green harness alone is not.
 - Config placement by provenance (assembly-tied vs cohort-tied) and the
 one-edit relocation sweep across node.py/rules/subworkflow/both JSONs:
 `references/reference-resource-integration.md` §Config placement by
 semantic ownership. Relocating a resource field (e.g. a hardcoded
 `GENOME_*` dict in node.py → `genome.references.<key>.<field>` in JSON)
 is a MIGRATION, not an addition: in ONE change set (a) put the value in
 the JSON field for EVERY sibling entry (real path where known, `null`
 placeholder elsewhere), (b) delete the old definition AND its fill
 helper AND its schema property, (c) re-point the consumer to the new
 path. Leaving the old key "as an optional override" creates two
 consumption paths for one physical resource — the user will call it
 out ("原来的X不是冗余了吗,其他基因组不增加这个字段吗"). Node.py
 hardcoding real resource paths is 硬编码 red-line: paths live in JSON,
 code only reads them.
 - A parser SENTINEL for an unfilled meta column (organism recorded as the
 literal "UNKNOWN") must be guarded where `run<Workflow>()` copies meta
 values into tool-facing config keys: written through verbatim it reaches
 a tool CLI far from its cause (`vep_install -s UNKNOWN` dies with "No
 matching species") and the meta's role stays invisible. Treat sentinels
 as MISSING at the registration boundary and fall back to the resolvable
 config value (e.g. genome.default), warning which source won.

- Writing a NEW analysis sub-module that mirrors an existing one (the
  user's "像 pseudobulk_go 建一个子模块" shape): copy the MODEL's full
  structure — engine script under `<module>/bin/`, `<module>/<module>.smk`
  with the same input contract / output set / receipt dual-write / config
  gate, README with a standalone-config example — then wire THREE
  surfaces in the same change: the parent subworkflow's `module` + `use
  rule` (config-gated by a `Params.<family>.<sub>.enabled` flag), the
  `run<Workflow>()` outfiles registration (same gate, plus a hard
  ValueError when `enabled=true` but a required species-style parameter
  is missing — never guess a species), and the workflow template config
  (gate key with null species default). Validate the ENGINE standalone on
  real upstream data in its container (the annotated table / VCF the
  rule will consume) BEFORE wiring, and validate the WIRING with a
  sandbox raw.json copy that flips the gate on — the default test DAG
  never loads a gated module. When registration blocks are duplicated
  across workflows (runFiberseq / runPacVar carry near-identical sv
  outfiles loops), a shared old_string matches BOTH — anchor the patch on
  the lines unique to each function (the first line after the block
  differs) or patch via a scripted per-anchor replace, never by retrying
  the same ambiguous patch.

- Extending a module's input-file FORMAT (a `chr:start-end` list syntax beside BED, a second table dialect) must land in EVERY layer that parses the file — bin engine, .smk wildcard-helper, node.py registration — and all copies must derive IDENTICAL panel/output names: registered outfiles are literal DAG targets, so a default-name mismatch (a `:`-only sanitize yielding `chr1_1000000-1010000` where the engine emits `chr1_1000000_1010000`) registers a path no rule can produce and the run dies at MissingOutput. Build default names from the parsed coordinates (`f"{chrom}_{start}_{end}"`), never by sanitizing the raw input string, and add every separator the new syntax can carry (`:` `=` for `[NAME=]chrom:start-end` rows) to the name sanitizer. When the config key renames in the same change: a "统一为 X" unification
  is a HARD cut — every read site takes the new key with NO `or old_key`
  fallback, old project configs are not migrated (raw.json regenerates over
  them), and script-internal identifiers (function parameter names) stay
  untouched — only the config key changes; a compatibility-window rename
  instead reads it as `p.get("new_key") or p.get("legacy_key")` in the smk and node.py, keep BOTH keys in the schema, and sweep every template JSON (workflow configs + module json + module_test config) with a count-asserted scripted replace.

- Data-driven unit discovery (glob_wildcards over an EXISTING output tree
  to drive per-unit rules) can match ZERO files and the DAG still builds
  green — an empty expand() is a silently trivial success ("1 of 1 steps
  (100%) done" in seconds is the signature). Read the real tree layout
  before writing the glob — intermediate levels (a per-sample segment
  above the analysis dir, a counter/split level between them) nest deeper
  than the obvious and an assumed shape matches nothing — exclude
  aggregate/summary tables from the
  scan (a `*_DEG.csv` glob also matching `all_pseudobulk_DEG.csv` inflates
  the count), and before trusting a green run assert the discovered unit
  count against an independent count of the input tree's per-unit files.
  When the discovered tree is produced by the SAME DAG (it does not exist at
  parse time), discovery must be a runtime checkpoint fan-out instead of
  `glob_wildcards` — see `references/snakemake-module-wiring.md`.

- A checkpoint's discovery index (its `output:` file listing units) is
  STALE-PRONE: it persists across config changes and keeps feeding old
  scope to every targets/input function built on it, so a newly added
  config scope filter (`modes: [gene]`) silently does nothing while the
  index still lists every mode. Before trusting a scope-filtered run,
  read the discovery index and assert its composition matches the
  configured scope; delete the index to force checkpoint regeneration.
  Scope filters themselves must key off the configured scope (units
  whose mode is in `modes`), not a hardcoded excluded mode — a
  "skip te" filter leaks every other out-of-scope unit when the index is
  stale.

- External names embedded in path segments (gene-set display names,
  comparison labels) carry path-significant characters, and three
  separate sites break silently on them: (a) `wildcard_constraints`
  character classes must ADMIT every character the names legitimately
  carry — a `[A-Za-z0-9._-]+` class stops matching gene sets with spaces
  and the rule vanishes from the DAG with MissingRuleException for
  outputs a sibling rule produces fine; (b) `shell(f"bash {script}
  >> {log}")` must `shlex.quote` BOTH paths — a space-bearing segment
  word-splits into exit 127 "command not found"; (c) filename STEMS
  built from external names must be sanitized (`/`, `:`, `*`, `?`,
  quotes) at EVERY construction site including plot-save helpers, not
  only the final `open()` — one name can enter both a directory segment
  and a filename, and a `/`-bearing name splits the save path into a
  non-existent directory (same family as sample ids carrying `/`).
  Mechanism for quotes specifically: snakemake EATS a leading single quote
  when parsing wildcards back from a target path, so the declared outputs
  (target-derived) and the run block's wildcard-derived paths diverge by
  that one character — MissingOutputException "parent dir not present"
  while the near-identical no-quote name sits in the parent listing.
  Therefore strip `'`/`"` from derived name TOKENS at the generator (every
  copy of the tokenizer) and keep the resolver's comparison form identical
  so token↔name round trips stay exact. When wildcard semantics are in
  doubt, a one-rule snakemake repro (output pattern + run block printing
  `wildcards.<x>`) settles it in one minute.

- Scripted INSERTION of directive lines into rule blocks (adding
  `resources:`, `threads:`) fails in three shapes that show up only at the
  damaged site's parse: (a) the block's last line may carry NO trailing
  newline and the inserted line glues onto it
  (`...suffix    resources:`) — after any insertion sweep, grep for
  `resources:`/`threads:` not alone on their line and split at the seam;
  (b) directive values may sit on the NEXT line (`threads:` then
  `        8`) — insert after the complete expression, never after the
  directive header, or the value lands inside the new block as a stray
  resource entry; (c) a rule's span as delimited by `^rule ` headers
  swallows module-level helper functions defined BETWEEN rules, so an
  "append at end of span" fallback lands inside a function body — anchor
  insertions before the next directive keyword
  (`^    (conda|container|params|run|shell|script|...):`) instead.
  `run_module.py --test all` over every touched file is the parse gate.

- Bulk .smk transforms fail in three structural ways that only surface at
  the damaged site's parse, so after ANY such transform grep for them and
  run the parse gate over every file touched since the batch STARTED
  (`git diff <boundary>..HEAD --name-only`), not just the currently-dirty
  ones — damage committed in an earlier batch pass never gets re-parsed
  otherwise: (a) a replacement spanning a whole `except ...:` clause can
  leave the except body orphaned with no header (the parse error names the
  line AFTER the orphan with "expected 'except' or 'finally' block") —
  restore `except Exception as e:` above the body and indent the body one
  level; (b) keyword-prefix classification (`^(rule|def|...)`) without a
  word boundary reads `rule_logger = ...` as a top-level keyword line and
  leaves it unindented inside the run block — boundary the regex
  (`^(rule |def |...)`) and grep `^rule_logger` afterwards; (c) an
  "inside run block" classifier that runs to the next rule keyword wrongly
  indents module-level constants trailing the run body (comment block +
  dict a later rule's `input:` reads at parse time) into the block —
  `git diff` for pure-indent-added lines and un-indent anything referenced
  at module scope.

- Modules and family subtools that no subworkflow references are never
  loaded by workflow-level tests, so their parse-time defects surface only
  when the module itself is loaded: a wrong `include:` `../` depth for
  their nesting level (family subtools need `../../common/common.smk`), a
  `config['a']['b']` bracket access on a fill-in key (crashes at PARSE,
  before any rule runs — harden module-scope access with `.get` chains),
  a module-level f-string or `int(None)` on a nullable config value. The
  `run_module.py --test all` sweep is the only gate that loads every
  .smk — run it after adding, moving, or renaming any module, and never
  read its [PASS] as parse-clean after a scope-moving edit (its tolerated
  stop window hides import-time NameError — see the module-scope sweep
  caveat). The harness only matches the one-level
  `modules/<stem>/<stem>.smk` layout — a nested family subtool dir
  (`modules/gatk/gatk_somatic/`) reports "No testable module matched";
  prove such modules with a scratch-config `snakemake -n` dry-run against
  the module .smk directly instead of looking for a test-unit name.

- Subworkflow .smk files wire modules unconditionally, and SOFT run/skip
  gating (enabled flags, optional analyses) lives ONLY in node.py's
  outfiles registration (outfiles drive the workflow). Do not wrap
  `module`/`use rule` blocks in `if not Params.skip_x` preference tests
  (the one legacy smk-side gate avoids a CONFLICT between two modules);
  keep the skip_* keys in the config schema and read them in
  `run<Workflow>()`, which registers or omits each module's outputs.
  HARD input conditions are the exception (user ruling: the judgment
  belongs at node.py's registration decision): when a module is
  meaningless without an input knob (BrdU read lists, motif BED — the
  module README's 边界声明 marks them), node.py judges the condition at
  registration and the subworkflow gates the `use rule` import on the
  SAME predicate (`if _replication_labeled:` shape), because explicit
  rule targeting bypasses the outfiles manifest — see the manifest-gate
  bullet below. Corollary: un-gating a
  module that sat behind a default-off gate is the first time the
  WORKFLOW ever parses it — sweep it before removing the gate for the
  defect shapes that survive a green `run_module.py --test`: f-string
  `{var}` inside `expand()` (evaluated as a Python name at parse →
  NameError; use string concatenation so the braces stay wildcards),
  bare null config values in `input:`, hand-built sample paths missing
  the configured suffix token (`bam_suffix`), and input/params lambdas
  naming variables never defined at module scope. Gate the change on
  `run.py --test <workflow>` PLUS a dry-run variant with the gate
  flipped on to exercise the conditional-input lambdas.

- **A node.py registration gate is a MANIFEST gate, not an execution
  gate.** With an analysis's required input knob EMPTY (labeled-read
  lists, motif BED, a comparison list), node.py warns and omits the
  outfiles — but the rule still executes when targeted (replay, explicit
  target) and writes EMPTY-but-successful deliverables: a figure with
  axes/reference lines only, TSVs with headers or nan rows. Diagnose an
  empty delivered figure in this order before suspecting the plot code:
  module logger counts ("labeled=0", "motifs=0", "typing skipped") →
  output TSV rows for nan → the materialized config's input knobs
  (raw.json Params) → the generated receipt .sh for missing CLI flags →
  upstream input feasibility (does the source data even carry what the
  knob expects). The decision point is node.py's registration (warn +
  omit outputs — never a silent rule-layer skip); enforcement for a
  hard-condition module is conditional `use rule` registration in the
  subworkflow on the same predicate, so `run.py --forcerun <rule>` dies
  with MissingRuleException instead of writing empties. Verify BOTH
  branches: `snakemake --list-rules --configfile <raw.json>` must show
  the module's rules when the knob is filled (test with a scratch config
  copy + dummy knob inputs) and none when it is empty, plus a dry-run of
  the explicit target on the empty branch. When rules must stay
  registered, the fallback is an engine exit non-zero naming the empty
  knob (or collapsing the rule's outputs at parse time) — a green empty
  run is the worst outcome because the artifact looks like a result.

- When node.py's registered outfiles DISAGREE with the subworkflow smk's
  module-config outdir, check `git status` + `git diff` on the smk FIRST:
  a dirty smk with renamed outdir segments is the user's in-flight layout
  unification and the SMK is authoritative — re-align node.py registration
  to the smk's paths in the same change (each drifted entry registers a
  target no rule can produce), translating removed smk gates into
  registration guards (e.g. register the spectrum output only
  `if designPairs:`) so gating semantics move to node.py.

- Tools that CONSUME raw.json (estimate_storage.py et al): raw.json records
  no workflow name (derive it by Dice-scoring the instance's Params+resources
  keys against every config/<wf>.json template, or ask via CLI), and input
  files live at `sample_params.raw_files` (post sample-params split) OR
  `Params.workflow.raw_files` (legacy runs) — read both. scRNAseq
  cellranger_dir mode legitimately has empty raw_files with inputs in
  `Params.workflow.cellranger_dirs` / `sample_params.cellranger_input_dict`.
  The `outfiles` list is the authoritative deliverable set for EVERY
  workflow (run<Workflow>() registers it) — size undeclared products via it.
- **subworkflow 转发给模块的 Params 是裁剪的,规则读 node.py 派生值必须留回退**:node.py 写进 raw.json 的 `Params.<tool>.<rule>.<key>`(如 `tmp-dir`)只有被 subworkflow 的模块配置 dict 逐 key 转发才到达规则;只转部分 key 时规则取到 None 并静默降级(gatk_somatic 丢掉 `--tmp-dir`,临时写入落到 java 默认)。规则侧用 `... .get(key) or tmp_dir_root()` 形态兜底(gatk_prepare 既有模式),改完用 `--test shell` 读回执 grep 参数值确认真的进了命令行——dag 测试不求值 params。临时写入一律经 run 命名空间(`tmp_dir`/`job_tmp_dir`,见 `docs/temp-space-cleanup-hardening.md`),清理只删自己名下命名空间。

- A hand-written gate model over node.py (e.g. the estimate_storage
  MANIFESTS) drifts silently from run<Workflow>() registration gates:
  `hifiasm_qc` is registered unconditionally per sample under its own
  `Params.hifiasm.qc.enabled` and pulls the whole hifiasm assembly into the
  DAG even with `Params.telomere.enabled=false`. When a gated manifest class
  and the registered outfiles disagree, trust the registration (run* is
  ground truth for what a run produces) and fix the class gate to the
  any-of condition actually used by node.py.
