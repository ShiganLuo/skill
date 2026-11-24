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

- A module's parameter form lives in TWO places: the module template
  `modules/<m>/<m>.json` and the already-materialized workflow config
  `config/<Workflow>.json` (`Params.<m>` section). The materialized config
  NEVER refreshes from the template on a plain rerun — changing only the
  module json leaves the workflow silently running the stale parameter form.
  When a module's config shape changes, patch BOTH files in the same change,
  then `python -m json.tool` both. The SIF env map follows the same
  two-place rule (see the sif() entry-255 pitfall above for the combined
  case).
