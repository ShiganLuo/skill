# Module integration checklist (接入流程)

Wire an EXISTING module (already has `<mod>.smk` / `.json` / `.schema.json` /
`.yaml` / `README.md` / `bin/`) into a workflow. Surfaces, in order:

## 1. Subworkflow (`subworkflow/<WF>.smk`)

- Module config dict: `ROOT_DIR`, `OUTDIR_ROOT`, `env=config.get("env")`,
  `indir` (upstream element dir), `outdir = f"{analysis_outdir}/<sub>"`,
  `logdir` (`{logdir}/sample` for per-sample rules, `{logdir}/group` for
  group rules; a module with both takes `logdir` + `logdir_combine`),
  `samples`, `Params: {"<mod_key>": params.get("<short_key>", {})}`,
  `resources`.
- Project config key is the SHORT name (`Params.replication`, `Params.rnap`);
  the module reads `Params.<family>_<name>` (`fiberseq_replication` …) — the
  subworkflow maps one to the other and injects resolved values (e.g. a
  reference path) into the module Params dict at this layer.
- `use rule <rule> from <mod> as <WF>_<rule>` per rule. Hard-condition
  modules get the `use rule` lines wrapped in `if <predicate>:` with an
  `else: logger.warning(...)` — see "Module gating" in the SKILL.md.

## 2. node.py `run<Workflow>()` — output registration

- Per-sample outputs go inside the sample loop (copy the `enable_track` /
  `enable_quant` pattern); group-level outputs after it; figures via
  `_figs(base, fmts)`.
- Format/feature fallbacks in node.py must byte-match the module .smk's
  `or [...]` defaults, or the registered manifest and the rule outputs
  diverge on an unconfigured run.
- Condition gate: `_enabled(datajson, "<short_key>")` plus the hard-input
  predicate; warn + skip registration when unmet.

## 3. Project config + both schemas + READMEs

- `config/<WF>.json`: `Params.<short_key>` block with `enabled` and knobs
  (copy module json defaults verbatim), plus `env` block entry
  `"<yaml-stem>": "<sif path>"` — a missing stem mapping makes `sif()` fall
  back to a nonexistent container path and jobs fail at container start.
- BOTH schemas: `modules/<...>/<mod>.schema.json` (usually pre-existing) and
  `config/<WF>.schema.json` mirroring it in the project style
  (type/nullable/required + default/description).
- Module README: drop any "未接入" marker, document the wiring, gate
  semantics, and the project-key ↔ module-key mapping. Family/workflow
  README index: update the wired/unwired module list.

## 4. Reference-asset fields (gene BED, repeat BED, …)

- Belong under `genome.references.<version>` next to `gtf`/`fasta`, NOT as
  flat module Params; pre-generate one file per genome version in the config
  (ALL versions, not just the project's) into the shared reference dirs.
- Fallback: when the configured value is invalid (missing or file absent),
  the module input resolves to a generator rule's output under the
  workflow's own outdir (e.g. `{outdir}/genome/genes_tss.bed`) — a workflow
  run must never write into the shared reference DB. The input path then IS
  a declared rule output and snakemake chains the generator automatically.
  Skip the module only when neither the field nor its source (e.g. GTF) is
  usable.

## Verification (before finishing)

- `py_compile` node.py + any new engine script; `json.load` every touched
  JSON; repo `SchemaValidatorUtil` on `config/<WF>.json` = 0 errors.
- Three-state gate tests via
  `snakemake -s subworkflow/<WF>.smk --configfile <cfg> --list-rules | grep
  <mod>`: (a) valid config → rules listed, no warning; (b) hard condition
  unmet → only the warning; (c) fallback state → rules listed AND
  `--dry-run <absolute output-file path>` shows the generator job feeding
  the consumer. Wildcard rules cannot be targeted directly — always dry-run
  a concrete output file path.
- `git diff --stat` must match exactly the intended file list (shared trees
  collect concurrent edits; see subagent-driven-development and github
  skills).
