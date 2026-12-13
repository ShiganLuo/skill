# Module naming is exact-match, case included

The module directory name is the canonical stem. ALL of these must equal it byte-for-byte:

- file names `<dir>/<dir>.smk` / `<dir>/<dir>.json` / `<dir>/<dir>.yaml`
- yaml `name: <dir>` field (the conda env name)
- `config["Params"]["<dir>"]` key that the .smk reads via `config.get("Params", {}).get("<dir>", {})`
- `config["env"]["<dir>"]` key (SIF path lookup — see pitfall below)
- schema property name in `<dir>.schema.json` AND the workflow-level schema (`config/<Workflow>.schema.json`)

Reference: `msi/msi.yaml` (lowercase dir, lowercase everything) and `Mutation_report/Mutation_report.yaml` (PascalCase dir, PascalCase everything) both match their dir exactly. `DRclass/drclass.yaml` (mixed case) was the bug — fixed by full rename to `DRclass/DRclass.yaml`.

## `sif()` looks up `config["env"][<yaml_stem>]` — rename in lockstep

In `modules/common/common.smk`, `sif(yaml_filename, rule_name)` extracts the stem via `os.path.splitext(os.path.basename(yaml_filename))[0]` and resolves the SIF path by priority:

1. `config["env"][rule_name]` — explicit per-rule map
2. `config["env"][<yaml_stem>]` — explicit module-level map (case-sensitive)
3. `<env_dir>/<rule_name>/<stem>.sif` — filesystem, only if file exists
4. `<env_dir>/<module_dir>/<stem>.sif` — filesystem fallback

**Pitfall**: if you rename `<tool>.yaml` → `<New>.yaml` but leave `config["env"]["<tool>"]` unchanged, the explicit map lookup silently misses (Python dict is case-sensitive) and you fall through to filesystem lookup or `ValueError: SIF path for '<New>' not found in config['env']`. Update filename and `config["env"]` key in lockstep.

## Renaming an existing module — full lockstep checklist

If a module's yaml/config naming drifted from its dir (e.g. lowercase yaml under PascalCase dir), fix ALL of these in one commit:

1. `git mv modules/<dir>/<old>.yaml modules/<dir>/<New>.yaml`
2. yaml `name:` field
3. All `conda: "<old>.yaml"` and `sif("<old>.yaml", ...)` sites in `<dir>.smk` (usually 2 per rule × N rules)
4. All `.get("<old>", {})` params lookups in `<dir>.smk`
5. `config["Params"]["<old>"]` and `config["env"]["<old>"]` in every config JSON: `config/<Workflow>.json` AND `modules/<dir>/<dir>.json`
6. Matching property name in every schema JSON: `config/<Workflow>.schema.json` AND `modules/<dir>/<dir>.schema.json`
7. Any `Params.<old>` mention in `modules/<dir>/README.md`

Verify:
```
grep -r '<old>\.yaml\|"<old>"\|Params\.<old>' workflow/Omics/   # must be empty
snakemake -s modules/<dir>/<New>.smk --list-rules                  # must list all rules
```

## Sub-tools in subdirectories

The 3-file pattern permits sub-tools with shared conda env:

```
modules/<tool>/
  <tool>.yaml           # shared conda env
  <tool>.smk
  <tool>.json
  <subtool>/
    <subtool>.smk       # conda: "../<tool>.yaml"
    <subtool>.json
```

Sub-tool yaml reference uses relative path `../<tool>.yaml` — the parent's stem still drives the `sif()` lookup, so the parent's `config["env"]["<tool>"]` key must match the parent yaml filename.

## Rule-name identity (user norm: 标识符必须和规则名相同)

A rule's name is the exact stem for every identifier that names its runs:
log and benchmark paths, the `setup_logger` name, timestamped receipt
basenames plus the plain receipt copy, the `sif(<yaml>, <name>)` per-rule
label, and the `rule_res(<name>)` resources key. All equal the rule name
byte-for-byte — renaming a rule (e.g. `<tool>_run` → `<tool>`) sweeps these
in the same change; a prefix-diverged survivor (`<family>_<tool>_run`
text beside a rule named `<tool>`) is a naming bug the user fixes by hand.

## Params keys: prefix-free RULE subsections, family-form namespace keys

Nested config parameter sections are named after the consuming RULE
(`Params.<mod>.<rule>.<key>`), never `Params.<mod>.<family>_<rule>.<key>` —
an workflow prefix on a rule-named subsection gets stripped on sight. The
MODULE-level namespace key is the opposite case: when a family's template
+ schema + smk + README quadruple agrees on a family form
(`Params.fiberseq_<subtool>` under a C 形态 submodule), keep it — the four
files are the Params contract, and renaming breaks every sibling config
for no gain. The live workflow config may use bare keys (`Params.censat`)
with the subworkflow's per-module config builder remapping to the family
form; that remap layer is the contract boundary, not an inconsistency.

## Renaming a rule — what moves and what does not

Rule names are prefix-free (`<module>_<action>`, never
`<workflow>_<module>_<action>`): run.py's `--forcerun`/`--forcerun-downstream`
auto-prefix the module's direct rule name with the workflow name, so a
prefixed rule name stacks into `<Wf>_<Wf>_*` and rerun-by-rule-name dies.
On rename, move IN LOCKSTEP (the "Rule-name identity" surfaces above)
plus: `Params.<mod>.<rule>` subsection keys in templates, schemas, and
every workflow config; `resources.<rule>` config keys; any node.py read of
those keys; README rule-name mentions. Do NOT move: module-side Params
NAMESPACE keys, subworkflow `module <name>:` declaration aliases, and
path segments (`modules/fiberseq/...`, yaml filenames).

## Bulk-rename mechanics (identifier sweeps across smk/json/config)

- **Substring collisions corrupt survivors**: a rename token can sit
  inside a longer identifier (`CLIP_bedtools` inside `iCLIP_bedtools`,
  `RNAseq_featureCounts_paired` inside `ncRNAseq_featureCounts_paired`).
  Apply in-map replacements as ONE regex alternation longest-first, and
  guard detection/sweep greps with `(?<![A-Za-z0-9_])token(?![A-Za-z0-9_])`.
  Afterward scan for doubled-name artifacts `\b(\w+)_\1\b` — a doubled hit
  is the fingerprint of a substring replacement that ate a longer name.
- **JSON keys need a context walk, never blind text replace**: the same
  identifier can be a `resources` key (rename) AND a `Params` namespace
  key (keep) in one file. Walk parsed JSON renaming keys by parent section;
  keep JSON text replacement for tokens that appear in only one role.
- **Re-serializing JSON rewrites formatting**: `json.dumps(indent=2)`
  explodes hand-formatted inline arrays (`["png"]` → multi-line) and the
  diff drowns the real change. After a key-walk, restore inline-array style
  key-by-key against `git show HEAD:<file>` (collapse only keys that were
  inline at HEAD).
- **Baseline before, compare after**: snapshot every affected file's parse
  state first (e.g. `snakemake --list-rules` rc + stderr signature per
  subworkflow), then require identical-or-better after — this is the
  lightweight form of the worktree baseline protocol and separates
  pre-existing failures from rename regressions in one pass.
- **Alias collision simulation**: before collapsing `use rule *` prefixes
  to `as <Wf>_*`, resolve each `module X:` snakefile (paths resolve
  relative to the subworkflow dir) and expand every wildcard module's rule
  list; duplicate expansion names mean the qualified prefixes are load-
  bearing and must stay.
