# Wiring a fiberseq module into the pipeline (接入流程)

"纳入流程" = three things (SKILL.md): module `.smk` rule, subworkflow `use rule`
wiring, node.py outfile registration. End-to-end recipe, in order.

## 0. Contracts to read first

- Parse-validate the module FIRST: `snakemake -s modules/<parent>/<mod>/<mod>.smk
  --configfile <module config> --list-rules` (C 形态 submodules live under
  `modules/<parent>/<sub>/`). An unwired module is never parse-tested by
  anything else, so it can sit in git truncated mid-rule or with another
  syntax defect that no lint or diff review catches — surface that before
  spending effort on the wiring.
- module `.smk`: rule names, which config keys it reads (`inputs.<name>.*`,
  `Params.<module_key>.*`, `env`, `indir`), every output path including
  per-format figure expansion (`[outdir + "/base." + fmt for fmt in formats]`).
- module `<mod>.json` + `<mod>.schema.json`: the module's default config
  shape — the template for what the subworkflow must supply.
- module README §1: input contract and parameter table.
- The most recent sibling `接入流程` commit (`git log --oneline --grep`, then
  `git show --stat <commit>`) is the authoritative surface checklist — its
  touched-file list is exactly the wiring surface (subworkflow smk, node.py,
  config/<WF>.json, config/<WF>.schema.json, module README,
  subworkflow/README.md, six files).

## 1. subworkflow/<WF>.smk — config + module + use rule

Copy the epi_drift / replication block form:

- `<mod>_config` dict keys: `ROOT_DIR`, `OUTDIR_ROOT`, `env`
  (`config.get("env", {})`), `indir` (the stage dir the module reads, e.g.
  `elements_dir` = common/4_elements for msp/nuc bed12),
  `outdir` (`f"{analysis_outdir}/<topic>"`), `logdir` (`{logdir}/sample` for
  per-sample rules); a MIXED module (per-sample + cross-sample rules
  together) additionally gets `logdir_combine` (`{logdir}/group` for its
  cross-sample rules) — pure per-sample or pure cross-sample modules pass
  `logdir` only, `samples`,
  `inputs.<name>` (per-sample path dicts derived from stage dirs; external
  user-supplied maps come from Params), `Params.<module_key>` =
  `params.get("<user_key>", {})` (whole-dict forward — gate keys like
  `enabled`/`groups` ride along harmlessly, house precedent), `resources`.
- `module` directive + `logger.debug` line + `use rule <rule> from <mod> as
  <WF>_<rule>` for EVERY rule including `<x>_result` aggregation rules.
- When the module has a required external input (gene BED, BrdU(+) read
  lists), wrap the `use rule` lines in `if <predicate>:` with a
  `logger.warning(...)` else-branch naming the unregistered rules. The
  subworkflow layer may conditionally register; modules.md forbids
  conditionals inside the module .smk, so this is the only legal place.
- User-facing Params key ≠ module key: the subworkflow renames (e.g.
  `Params.nucpos` → module `Params.fiberseq_nucpos`). node.py reads the USER
  key; the module smk reads the module key. Keep both straight.

## 2. node.py run<WF>() — outfile registration

- Register every rule output with a path exactly matching the smk output
  (under `{outdir}/fiberseq_analysis/<topic>/` for Fiberseq).
- Figures: `_figs(base, fmts)` where fmts =
  `Params.<user_key>.<rule>.formats or [<fallback>]` — the fallback must
  equal the module smk's own `or [...]` fallback.
- Group rules register once outside the sample loop; sample rules inside.
- Enable gate: `_enabled(datajson, "<user_key>")` (=`Params.<key>.enabled`,
  default True). If the analysis needs an external input map (e.g. BrdU(+)
  read-name lists), gate on that map too: warn + skip when empty, so legacy
  configs don't suddenly run the new step. This judgment — whether the
  module's conditions hold — belongs at node.py output registration; the
  decision is "register the module's output files or not".
- The registration gate alone is NOT enforcement: `run.py --forcerun
  <WF>_<rule>` targets the rule by name, bypassing the outfiles boundary
  entirely, so a gated-off module still runs with empty inputs and writes
  empty outputs (exit 0). Mirror the SAME predicate at the subworkflow
  `use rule` registration (§1); explicit targeting then fails
  MissingRuleException behind the warning instead of producing junk.

## 3. Config template + schema

- `config/<WF>.json`: `Params.<user_key>` block mirroring module params +
  gate keys; `formats` default `["png", "pdf"]` (repo default).
- A gate-armed external-input key (pairs table, BrdU(+) read lists) defaults
  to `null`/empty in `config/<WF>.json`. A placeholder path there passes the
  non-empty gate and turns every workflow run into a DAG-time
  MissingInputException for data that is supposed to be optional-until-set.
- `resources.<rule_name>` entries only take effect if the module .smk calls
  `rule_res("<rule_name>")` with the FULL rule name — a tool-stem call
  (`rule_res("<mod>")` for rules `<mod>_<action>`) silently misses the entry
  and defaults apply unnoticed. Fix such call sites at wiring time and add
  one `resources` entry per rule.
- `config/<WF>.schema.json`: same fields with type/default/short description
  (mirror the epi_drift block style in the same file).
- `env`: `sif()` resolves `config["env"][<rule_name>]` first, then
  `config["env"][<yaml_stem>]`, then `<env_dir>/...` on disk — one key is
  enough; the module template's `env` entry names the right stem. A
  pre-existing recorded raw.json predates new env keys: replaying it shows
  `sif(): fallback container ... does not exist` warnings — add the key to
  the recorded raw.json too (a fresh run.py regenerates raw.json from the
  template and picks it up).

## 4. Docs

- module README: replace the "当前未接入" boundary note with the wiring
  note (rule name, where inputs derive from, user config key, skip behavior).
- `subworkflow/README.md` 主要模块 list: one bullet (function + enable
  condition).

## 5. Verify (mandatory)

1. `json.load` every edited JSON; `python -m py_compile node.py`.
2. Parse smoke:
   `snakemake -s subworkflow/<WF>.smk --configfile config/<WF>.json -n`
   (snakemake 9.x lives in the `smk` conda env on this host, not on system
   PATH) — proves the module block parses and all includes load.
3. DAG reachability: the same command with explicit output target(s) of
   the new rule — Job stats must list the renamed rule (`<WF>_<rule>`). This one
   check proves use-rule wiring AND node.py path alignment together
   (path drift otherwise surfaces as "Nothing to be done" or
   MissingRuleException at real runs; see also
   `node-py-subworkflow-alignment.md`). The target must match the rule's
   declared output STRING: rule outputs are literal f-string paths built
   from `Params.workflow.outdir`, and run.py passes an ABSOLUTE outdir at
   real runs (run.py `abs_outdir = os.path.abspath(...)`). The template
   `config/<WF>.json` carries a relative placeholder outdir — testing the
   DAG against it with an absolute target yields a false-negative
   MissingRuleException ("No rule to produce /abs/...") even with perfect
   wiring. Always absolutize `Params.workflow.outdir` in a scratch config
   copy first, then target the absolute path.
4. Gate two-branch test (hard-gated modules): `--list-rules` once with the
   required input unset (expect the warning line and NO `<WF>_<rule>`
   entries) and once with it pointing at any existing file (expect every
   rule listed). Both branches must hold before declaring the wiring done.
