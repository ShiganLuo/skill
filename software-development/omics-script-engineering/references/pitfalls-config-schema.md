# Config 与 Schema 同步

Trigger: changing any module config shape, schema edits, config keys.

- Scope discipline on bulk refactors: rule-per-key scoping touches the
  `Params` namespace ONLY — top-level `Procedure`/`conda`/`gtf`/`tmp_dir`-style
  shared reads stay byte-identical to the pre-change baseline; folding one
  into `Params` is wrong and the fix is a `git show <baseline>:<path>`
  revert, not a rewrite. A rename that unifies a key ships NO compat alias
  or fallback read — regenerate raw.json instead (test config is cheap to
  rebuild) and leave bin/ script internals alone. Implement the requirement
  literally: the user names the scope and mechanism ("only Params", "a
  judgment at the end of run"); do not widen the scope or bolt on
  protective extras (placeholder outputs, defensive restructuring) —
  extras get rejected on sight.

- Display names in configs (buckets/filters/columns) must EQUAL their
  match semantics — never narrower (a family-keyed bucket named after one
  subfamily misleads about what is counted). Name after the match layer
  (subfamily list -> representative name; family -> family name; class ->
  class name); audit name vs the values actually matched in the data.

- Config-derived iterable normalization and cross-surface key drift
  (three-surface diff, `*_config` whole-Params forwarding, scope-prefixed
  lists): `references/params-rule-scoping.md` §配置派生值规范化与跨界面键漂移.

- Workflow-level schema drift is SILENT and bidirectional: `SchemaValidator`
  checks only keys the schema declares, so config keys the schema omits pass
  unvalidated and schema-side mistakes fire on nobody — `run.py --test` can
  stay green while a generated raw.json fails validation outright. After
  adding, deleting, or retyping any key, sync `config/<Wf>.json` ↔
  `config/<Wf>.schema.json` explicitly: a scripted key-coverage walk of the
  json's keys against the schema's properties (treat an
  `additionalProperties` node as covering its dynamic child keys), then
  `SchemaValidator.validate()` on BOTH the template json AND a generated
  raw.json. The template pass catches `required: true` on
  registration-injected fields (empty until node.py fills them — false
  "Required field is empty"); the raw.json pass catches type declarations
  copied from the template's null placeholder VALUES (`"type": "null"` on
  paths node.py fills with real strings at registration: the template
  validates clean, every real run fails). Same discipline as the module
  json/schema pair above, applied to the workflow pair.

- Constrain a config field to a fixed value set with the schema's enum
  idiom: `"type": "enum", "values": [...]` (the ncRNAseq style) or a
  scalar's `"enum": [...]` key. Enforcement fires ONLY in
  `cast_extra_args` (the CLI `--Params` override path) — `validate()`
  (the config-file path) never checks enum membership, so an illegal
  value in the file itself still passes; if it must be caught at config
  load, add the check to `_validate_node` in the same change. List-valued
  fields are checked per ITEM, not as a whole.

- Inserting a config key with a textual patch can leave a DUPLICATE
  same-name key when an older entry survives nearby — JSON parses
  last-wins silently, so the stale entry overrides the new one and the
  config lies about its own value. After any key-insert patch, grep the
  key's occurrence count in the file and parse with an
  `object_pairs_hook` duplicate detector (plain `json.load` will not
  tell you), then print the parsed value of the touched key.

- A module's parameter form lives in TWO places: the module template
  `modules/<m>/<m>.json` and the already-materialized workflow config
  `config/<Workflow>.json` (`Params.<m>` section). The materialized config
  NEVER refreshes from the template on a plain rerun — changing only the
  module json leaves the workflow silently running the stale parameter form.
  When a module's config shape changes, patch BOTH files in the same change,
  then `python -m json.tool` both. The SIF env map follows the same
  two-place rule (see the sif() entry-255 pitfall above for the combined
  case).

- The FULL knob surface of a module is FIVE layers: module json defaults,
  project/workflow config, the module's OWN schema, the top-level workflow
  schema, and the module README (parameter table + config example). A knob
  change that touches four of five is NOT done — the missed layer is found
  by the user asking "did you update X?", which counts as a failure. Audit
  bidirectionally: grep the module .smk for every `config.get` to enumerate
  the knob surface, then diff against all five layers in BOTH directions —
  a key the smk reads but no layer declares is an INVISIBLE knob (add it),
  a key declared but never read is a DEAD knob (remove it from all layers
  including README prose that documents it).

- A tunable parameter must be VISIBLE in the module json with an explicit
  neutral default value — never encode "default = no restriction" by
  deleting or omitting the key. `"modes": []` (empty list = consume
  everything upstream produced) is findable and editable in place; a
  missing key is invisible and the user cannot locate the control. The
  consumption-knob semantic: explicit value RESTRICTS, absent/empty CONSUMES
  ALL upstream products, and discovery derives categories from the upstream
  tree so new upstream categories flow through without a code change.

- Never pin a project-specific value as a module template default: the
  template `modules/<m>/<m>.json` merges into EVERY project's generated
  raw.json, so a leftover default (e.g. `species: "macaque"` from the
  macaque project) silently poisons other-species runs at the layer nobody
  audits. Species-class knobs derive from `genome.default` (resolve_genome
  alias) at generation time — fill when absent, RAISE on an explicit
  mismatch, never silently replace (the stale value must surface). Pair
  with a SYMBOL case-convention warning on custom GMT inputs (all-caps =
  human/macaque, Title-case = mouse); go-kegg.r hard-matches GMT members
  verbatim so a cross-species GMT enriches nothing. Model:
  `pseudobulk_go.go_kegg.species` + `_fill_pseudobulk_go_species` in node.py.

- `*logdir*` keys are part of the test-fixture contract: the harness
  absolutizes only keys PRESENT in the materialized config, so a
  logdir-family key the template+schema omit falls back to the .smk's
  relative default (`config.get("logdir_combine", "log")`) and snakemake —
  whose harness subprocess runs with cwd = the repo root — drops logs into
  the repository. Declare every logdir-family key the .smk reads in BOTH
  the module json template and its schema (template value = the .smk's own
  literal default, kept relative so the absolutizer anchors it under
  outdir). Never use `""` as the placeholder: `get(key, default)` defaults
  only on ABSENT keys, so `""` is present and `os.path.join(outdir, "")`
  plus a trailing literal re-roots the path at `/`. Derived fallbacks
  (`config.get("logdir_combine", logdir)` off the already-absolute `logdir`)
  are safe as-is — do NOT add keys to them, a filled literal would override
  the correct derived path. Harness hardening on the same contract:
  run_module.py fills schema-declared logdir-family keys absolute when
  absent/blank.
