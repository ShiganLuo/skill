---
name: omics-smk-spec-first
description: Use before writing Omics .smk. Load spec checklist first.
---

# Rule

Before writing or editing ANY `.smk` file in `workflow/Omics/modules/`, load the spec checklist and follow every item:

```
skill_view(name='omics-script-engineering', file_path='references/module-spec-compliance-checklist.md')
```

Also read `modules/modules.md` for the authoritative spec (the checklist is a distillation, not a replacement). Then pick a reference module with the same shape (per-sample = `msi.smk`, cross-sample = `trgt.smk`) and mirror its structure.

# Why

Writing a non-conformant .smk and fixing it after the user complains is a recurring failure. The checklist covers the mandatory rules that are commonly missed:

- Naming coupling (yaml filename + `name:` + `config["env"]` + `config["Params"]` all = module dir name)
- Global area: only config 一等字段 / 指令派生名 / input 函数 — no helper functions, no if/else, no abbreviations (`SAMPLES`→`samples`, `PROC`→`Procedure`)
- run: block template (`open(log_path, "w")`, `setup_logger`, `rule_logger.info` start/Executing, `rule_logger.error` + `raise RuntimeError`)
- `" ".join(shlex.quote(str(x)) for x in cmd)` — NEVER `shlex.join()` (Python < 3.8 conda envs)
- `plain_script` = `f"<rule>_{wildcards.sample_id}.sh"` (per-sample rules)
- `echo "<tool> <action> for {sample} was completed successfully"`
- Thread exports (`OMP_NUM_THREADS={threads}` etc.) for rules with `threads:`
- Optional files: unpack input function (pattern 1) or `[x] if x else []` (pattern 2) — NEVER return `None`
- Flow control (§输出决定流程走向): outputs decide which rules run — an
  input function may NEVER gate flow (conditional branches there move the
  gate into `*_targets` functions or node.py registration), and "接入
  流程" means node.py outfile registration + `config/<Workflow>.json`
  Params/resources entries, not module defaults alone
- Every module MUST have `rule <name>_result:` aggregation rule
- `wildcard_constraints` char classes must accept every character real
  data uses (gene-set display names contain spaces, parentheses,
  commas, slashes and quotes — e.g. `Cell adhesion molecule (CAM)
  interaction`, `'de novo' protein folding`); sanitize PATH tokens with
  a dedicated `path_set` (space/slash/comma → `_`, single and double
  quotes STRIPPED — snakemake eats a leading quote in wildcard values
  and the declared output diverges from the on-disk file by one
  character), keep display names verbatim, and prefer a permissive
  class like `[^/]+` for name-derived wildcards; an over-strict class
  turns a resolvable target into MissingRuleException while the
  unconstrained wildcard resolves it fine
- paths interpolated into `shell()` (`plain_script`, `log_path`) need
  `shlex.quote` even where modules.md's template shows them bare — names
  with spaces split the command line and fail with exit 127
- scope config (modes/counters) gates discovery AND every consumer:
  each `*_targets` function AND any input function that enumerates an
  index product (chain/policy inputs per row × fan-out) — one
  unfiltered consumer resurrects the excluded units' products as jobs
  and dominates the job count (see pseudobulk_go README §1.6 for the
  counting formulas); shared checkpoint outputs (e.g. `units.txt`) are
  not invalidated by a config change — delete the checkpoint output
  after a scope change to force regeneration, or stale rows leak past
  the new scope
- two rules differing only in an output stem (figure kind) merge into ONE
  rule with a constrained `{stem}` wildcard; the policy table/decision
  script picks the stem per row and output paths/filenames stay unchanged
- every wildcard used in `log:` / `benchmark:` / filename suffixes must
  ALSO appear in the rule's `output:` (or an input resolvable from it) —
  a `{set}` (or similar) only in the log path raises RuleException at
  PARSE time and takes the WHOLE smk down, not just that rule; embedded
  `compile()` checks of rule bodies never catch it. After any rule
  addition, parse-validate the file (`--list-rules` or a `-n` dry-run on
  a real absolute target) before declaring the edit done
- a configurable output LIST (figure files × formats) may be EMPTY under
  a tables-only config — never index `output.<list>[0]` inside a `run:`
  block; derive the output dir from a guaranteed scalar output (the
  table), or the rule crashes only when that config variant runs
- aggregation targets built from checkpoint products make `--dry-run`
  list ONLY the first unmet checkpoint per `*_targets`/input function
  plus the sentinel rules (e.g. six jobs on a freshly deleted tree);
  the real run expands right after `Updating checkpoint
  dependencies`. That is checkpoint semantics, not an input/output
  design flaw — answer "why does `_result` not pull all rules" from
  this rule, and verify pull-through with a one-unit real run instead
  of arguing from the dry-run list. `--forcerun <module>_result` forces
  only the panel rule; when the output tree is deleted, every missing
  product is pulled already and no forcerun is needed
- rules in these smks are separated by shared `*_targets` functions and
  helpers; when deleting a rule block, cut from the rule header to that
  rule's own end (grep first what sits between its end and the next
  `rule`/`checkpoint` header), then assert every `def` in the file still
  occurs exactly once — a "to the next rule" regex on a block that
  precedes shared helpers silently eats them and `done` dies at DAG
  build with NameError
- `_require` must NEVER run at module .smk global scope: `use rule * from
  <module>` parses the snakefile even when the module is disabled, so a
  global `_require` raises ValueError at parse time and takes down every
  target of the subworkflow (unrelated modules included). Validate at the
  consumption point instead — inside the input function (sawfish/gtfbuild/
  telocen_norm pattern) or a params lambda; a disabled optional module must
  parse with every reference key empty
- per-sample input functions on wildcard rules must resolve to
  PATH-PATTERN strings (`indir + f"/{sample_id}/{sample_id}{suffix}"`),
  never a sample→path dict lookup: a missing key raises KeyError →
  InputFunctionException, which the run_module test harness's placeholder
  machinery cannot catch (it stubs only MissingInputException within
  test_roots) and the whole --test DAG dies on TestSample placeholders.
  Dict-map inputs stay valid only for wildcard-free rules. Reference-file
  schema fields need a `"path": "file"` marker or the test-path injector
  leaves them null and `_require` fails (depth:
  `references/pitfalls-testing-gates.md`)
- subworkflow defaults for node.py-generated config must use
  `d[k] = d.get(k) or default`, never `d.setdefault(k, default)`:
  generated configs ship `""`/`[]` placeholders for unset keys, and
  setdefault keeps those empties, so the default silently never applies
  and `_require` fires despite the defaulting code

# Verification (before finishing)

```bash
snakemake -s modules/<Name>/<Name>.smk --configfile <config>.json --list-rules
```

Must list all rules including `<name>_result`, with no `sif()` warnings.

Standalone DAG test (run_module harness): required reference keys filled
via `_require` cannot stay empty in the module json template — the harness
only auto-creates placeholders for MissingInputException within
`test_roots = [outdir, assests/test/data, indir]`, and empty-string
`_require` keys fail earlier with ValueError. Repo convention: keep a
`module_test/<module>_<module>/config.json` (coactuation precedent) with
`indir = assests/test/data/fastq`, `outdir`/`logdir` = the module_test dir,
`ROOT_DIR` = repo root, `env` carrying the explicit sif mapping, and every
required reference pointing at a real tiny file under
`assests/test/data/<topic>/`. Then:

```bash
env -u PYTHONPATH PATH="$HOME/miniforge3/envs/smk/bin:$PATH" \
  ~/miniforge3/envs/smk/bin/python run_module.py --test dag \
  --snakefile modules/<dir>/<Name>.smk \
  --config module_test/<module>_<module>/config.json \
  -o module_test/<module>_<module>
```

Pass = the run ends with `cleaned tmp namespace`; `--snakefile` paths are
relative to the repo root and must include the `modules/` prefix.

Target files passed to a module smk invocation must be ABSOLUTE paths —
relative targets (even from the correct cwd) make snakemake 9 fail rule
matching with MissingRuleException for existing outputs that absolute
paths resolve fine ("no rule to produce ..." while the batch script using
absolute paths succeeds). Debug MissingRuleException by re-running with the
absolute form before suspecting input functions. The dual trap: rule
outputs are literal f-string paths over the config outdir, so an absolute
target matches only against equally absolute DECLARED outputs — real runs
get that because run.py passes an absolute outdir, but a template/scratch
config's relative placeholder outdir makes a perfectly wired rule
unmatchable and the reachability test reports the same MissingRuleException.
Absolutize the outdir key in a scratch config copy before DAG-target tests.

Interpreter for verification runs (2026-11-30): use snakemake from
`~/miniforge3/envs/smk/bin/` and run `run_module.py` under
`env -u PYTHONPATH` — the default `python3` (Hermes and miniforge base)
lacks `pyyaml`, and a stray PYTHONPATH contaminates SIF import probes.
run_module.py shells out to the bare `snakemake` binary, so prepend the env
to PATH too:
`env -u PYTHONPATH PATH="$HOME/miniforge3/envs/smk/bin:$PATH" ~/miniforge3/envs/smk/bin/python run_module.py --test shell -m <Name> -o <scratch>`.
