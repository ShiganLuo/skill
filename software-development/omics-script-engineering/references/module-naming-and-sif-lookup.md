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
