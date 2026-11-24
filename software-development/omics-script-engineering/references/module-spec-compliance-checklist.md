# Module spec compliance checklist (distilled from `modules/modules.md`)

When user asks to audit or fix a module's spec compliance, check each item below.
Read `modules/modules.md` for the authoritative spec — this file is a checklist for auditing, not a replacement.

## 修改决策原则 (standing preferences)

- **Semantic choices get evidence first**: when a change decides which input form/suffix/parameter is scientifically right (raw vs dedup BAM, one tool mode vs another), verify against primary sources (literature + the installed tool's source) BEFORE changing code, then record the rationale with citations in the module README — never settle it by preserving whatever the old code happened to do.
- **Unify, don't twin-fix**: when two rules/functions duplicate a convention and diverge (the classic cause of "call used .bam, diff used .dedup.bam"), collapse to ONE source of truth (a shared input function the other composes from, or a config layout param like `bam_suffix`) instead of patching both copies.
- **Docs describe verified reality**: README sections state what the code and installed tool actually do (file names, CLI flags, cleanup behavior) after an executed check — not what upstream documentation or old code claims. Expand domain acronyms at first use (e.g. HSP, NAHR) — users meet them in figures/outputs before they read the methods section, and an unexplained abbreviation reads as a docs gap.

## Naming coupling (verified: msi, Mutation_report, XenofilteR)

| Artifact | Must equal module dir name | Why |
|---|---|---|
| yaml filename | `modules/<Name>/<Name>.yaml` | `sif()` uses yaml stem as `config["env"]` lookup key |
| yaml `name:` field | `name: <Name>` | conda env name, must match for clarity |
| `config["env"]["<Name>"]` | SIF path | `sif("<Name>.yaml")` resolves via `config["env"][stem]` |
| `config["Params"]["<Name>"]` | module params dict | module reads `config.get("Params").get("<Name>")` |
| `.smk` / `.json` / `.schema.json` filenames | `modules/<Name>/<Name>.*` | module discovery, `run_module.py` auto-detects |

**Pitfall**: Renaming the yaml file REQUIRES renaming `config["env"]` key in every `config/<Workflow>.json` that uses the module. `sif()` lookup chain: `config["env"][rule_name]` → `config["env"][yaml_stem]` → `<env_dir>/<rule_name>/<stem>.sif` → `<env_dir>/<module_dir>/<stem>.sif`. A mismatch silently falls through to filesystem lookup and warns.

## Global area rules (§模块全局区)

Only THREE things allowed after `include: "../common/common.smk"` + config reads:
1. **config 一等字段**: direct reads (`outdir = config.get("outdir", ...)`, `samples = ...`, `Procedure = ...`)
2. **指令派生名**: derived values for parse-time directives (`output:`/`log:`/`threads:`). Variable name = config 原名 (NO abbreviations like `PROC` for `Procedure`)
3. **input functions**: declare/chain input files

VIOLATIONS (grep for these):
- Helper functions in global area (anything that's not an input function)
- `if/else` blocks in global area (ternary `x if c else y` in directives is OK)
- Config shape assertions/validation (belongs in schema + node.py)
- Abbreviated aliases (`PROC` → use `Procedure`)
- Config globals referenced directly in `run:` blocks (must go through `params:`)

## run: block requirements (§标准模板 + §要点)

| Requirement | Wrong | Correct |
|---|---|---|
| Log clearing | `open(log_path, "a").close()` | `open(log_path, "w").close()` |
| Logger | (none) | `rule_logger = setup_logger("<rule_name>", log_file=log_path)` |
| Start marker | (none) | `rule_logger.info(f"Start ... at {current_time}")` |
| Command log | (none) | `rule_logger.info("Executing: " + " ".join(cmd))` |
| Error handling | `except: raise` | `rule_logger.error(...)` + `raise RuntimeError(..., check log file ...)` |
| Shell join | `shlex.join(cmd)` (Python 3.8+) | `" ".join(shlex.quote(str(x)) for x in cmd)` (3.3+) |
| Shebang | `#!/usr/bin/env bash` | `#!/bin/bash` |
| echo marker | `echo "script completed successfully"` | `echo "<tool> <action> for {sample} was completed successfully"` |
| plain_script | `"<rule>.sh"` | `f"<rule>_{wildcards.sample_id}.sh"` (per-sample rules) |

Cross-sample rules (no wildcards): echo drops the sample clause (`echo "<tool> <action> was completed successfully"`) and `plain_script` is a fixed `"<rule>.sh"` (one job per rule, no concurrency race). Per-sample arguments for cross-sample commands (joint-call `--sample` dirs etc.) come from the rule's actual input files (e.g. parent dirs of per-sample marker inputs), NOT from a config sample list alone — a config-only list goes empty in standalone runs and the receipt silently loses required args; raise naming the config key when empty.
Tool executables (`Rscript`, `python3`, `samtools`) come from `params: x = Procedure.get("<tool>") or "<tool>"` — never hardcode in the cmd.
Many legacy modules still use `open(log_path, "a")` from an old repo-wide sweep — do NOT copy them; the spec standard is `"w"` (clear old logs; the receipt's `shell(... >> log_path)` appends separately).

## Thread-limiting exports (§线程限流)

Rules with `threads:` MUST export before the command in the shell script:
```bash
export OMP_NUM_THREADS={threads}
export OPENBLAS_NUM_THREADS={threads}
export MKL_NUM_THREADS={threads}
export NUMBA_NUM_THREADS={threads}
export VECLIB_MAXIMUM_THREADS={threads}
```
Value comes from run-block `threads` variable (from `rule_res()` → `threads:`). Never hardcode.

## Optional file inputs (§可选文件的两种合规写法)

- **Recommended (pattern 1)**: input function returns dict; only include optional files if configured. Run block: `getattr(input, "gtf", "")` safely.
- **Pattern 2**: `[x] if x else []`. Run block: `if input.x:` gate.
- **NEVER** return `None` from an input lambda — Snakemake raises `InputFunctionException: Function did not return str or iterable of str`.
- **NEVER** wrap a single string in a one-element list then `[0]`-unpack it (noise).

## Consumed files must be declared in input (§输入文件校验, 强制)

Every file a rule consumes (GTF, fasta, indexes, databases) goes in `input:` — paths hidden in `params:` or run blocks only fail mid-job at execution time, while `input:` paths fail at DAG build before any job starts. Run blocks read them as `input.gtf` etc.; `unpack()` of an input-function dict is the recommended shape. This catches missing/wrong paths in dry-run, and config-only values (like a GTF) still belong in the input dict.

Input directive traps (static greps pass; the module still dies at run time):
- A dict-returning input function MUST be applied as `unpack(fn)` (or `**fn()` for parse-time dicts) — a bare dict passed positionally (`input: fn()`) leaves `input.<key>` unresolvable in the run block.
- List-valued inputs must be spliced into the cmd (`*[str(x) for x in input.bams]`) — `f"{input.bams}"` renders a Python list (`['a', 'b']`) into the shell script.

## Aggregation rule (§收尾规则)

Every module MUST have `rule <name>_result:` with `input:` listing main outputs for node.py:
```python
rule <name>_result:
    input:
        summary = outdir + "/<Name>_summary.tsv",
        per_sample = expand(outdir + "/{s}/{s}.<output>.tsv", s=samples.keys()),
```

## Resource path discipline (§配置错误的归属)

Modules NEVER hardcode absolute paths to reference data, SIF containers, or databases. All resource paths come from config:
- **SIF containers**: use `sif("<tool>.yaml")` — it chains `config["env"][rule_name]` → `config["env"][stem]` → `<env_dir>/` filesystem fallback. Cross-module: `sif("../<other>/<other>.yaml")`.
- **Reference data** (fasta/GTF/BED/signature matrices): read from `config["genome"]` or `config["Params"]` — the value may be absent (raise a clear `ValueError` naming the config key to set), but NEVER fall back to a hardcoded path with `or "/data/..."`.
- **argparse defaults in `bin/*.py`**: CLI args for paths should be `required=True` — the .smk passes them from config. A `default='/data/...'` is a stale-path time bomb.
- Error message text MAY contain example paths to help users fill config — that's documentation, not a violation.

**Audit grep** (must return 0 for `.smk`/`.py`):
```bash
grep -rn 'or "(/data|/home)' modules/ --include='*.smk'
grep -rn 'default="(/data|/home)' modules/ --include='*.py'
grep -rn 'or .(/data|/home)' modules/ --include='*.smk'
```

## Receipt orchestration: one engine command (§逻辑收敛, 强制)

A receipt `.sh` stitching 2+ stages (tool call + annotation/conversion + `rm` cleanup) is multi-stage orchestration — collapse it to ONE engine invocation (`python`/`Rscript bin/<engine> ...` + echo). The engine's `main()` orchestrates stages, writes the declared outputs on every exit path, and deletes intermediates. Delete intermediates only AFTER all conversions succeed, so a failed run can retry without rerunning the expensive tool.

Engine CLI args and output filenames must match the INSTALLED tool version's real contract — not docs, READMEs, or the tool's return-value names (return names ≠ file names is a recurring trap). Docs drift from binaries even across patch versions: a flag documented for version X can be absent from the pinned X+1 binary and fatal when passed — verify EACH wired flag against `<tool> --help` in the container, not against the upstream user guide:
- R packages: deparse the installed namespace WITHOUT loading it (loading fails when the env's shared libs are broken): `apptainer exec <sif> Rscript -e 'e<-new.env(); lazyLoad("<lib>/R/<pkg>", envir=e); cat(paste(deparse(e$<fn>), collapse="\n"))'`. List objects with `ls(e, all.names=TRUE)` first (dot-functions are hidden otherwise), then grep deparsed text for `write.table`/file-name literals and function signatures.
- CLI tools: run `<tool> --help` inside the container.

R engines: no `"""...""""` docstrings — that is a syntax error in R; function docs are `#` comment blocks above the function. Never pass `default = character(0)` (or any empty vector) to R `argparse::add_argument` — R argparse generates a Python snippet and an empty default emits bare `default=`, a SyntaxError at parse time; absent optional flags arrive as NULL (gate with `length(x) > 0`).

## SIF rebuild (after yaml/dep changes)

Build from the def's own directory — `%files` sources resolve against the build CWD (`cd modules/<Name>`, then `apptainer build --fakeroot --force <env_dir>/<Name>/<Name>.sif <Name>.def`); building from the repo root dies with `unable to copy files ... stat failed`. Old R/Bioconductor stacks (R 3.x + Bioc ~3.10 era) need `openssl=1.1` pinned and channel order `conda-forge → bioconda → defaults`, else compiled `.so` (rtracklayer) die at `dyn.load` on `libssl.so.1.1`. Finish verification by running the module's entry script on toy/package-shipped fixture data and asserting the declared output files appear — `library()`/import probes miss undeclared deps (an R engine's `library(argparse)` with no `r-argparse` in the yaml) and CLI-generation bugs. No simulator needed for alignment-based callers: generate a small random reference (1-2 Mb), hand-write a SAM of reads sampled from it (fixed length, `*` quality, ~0.1% substitutions, random positions), then `samtools sort` + `index` in a container — enough to drive discover/call/segmentation paths end-to-end and exercise any post-processing engine on the tool's REAL output. Deeper build pitfalls live in `apptainer-sif-build-pitfalls` and `conda-yaml-dependency-auditing`.

## Stale config path sweep (after a directory migration)

When a shared resource directory moves (e.g. `/home/luosg/Database` → `/data/16T/Database`), grep ALL config files for the old root and fix in bulk:
```bash
grep -rln '/old/root' config/ --include='*.json'
# then patch replace_all in each file
```
Affected keys: `env.env_dir`, `env.<tool>` SIF paths, `genome.*.fasta`/`fai_index`/`gtf`, `signature_matrix`, IGV asset URLs. Do NOT limit the sweep to the module that surfaced the problem — every config that references the old root is broken.
The sweep is NOT only `config/*.json`. Also fix: module READMEs, example paths in `.smk` error-message strings, module `<tool>.json` templates, and hidden/gitignored test fixtures (`module_test/**/config.json`) — default content searches skip hidden/gitignored files, so one stale reference survives an apparently clean `grep` (search with an explicit path or `terminal grep -r`). After the sweep, resolve every rewritten config value (e.g. each `signature_matrix`) and assert the file exists on disk — the move is done when all point at real files.

## Patching existing modules

After ANY patch to a `.smk`/`.py`, assert each touched name is defined exactly once (`grep -c "def <name>"` must be 1). Python last-definition-wins silently: a stale duplicate later in the file shadows the new code and the symptom is config values that seem ignored while the visible source looks correct. When a config value appears ignored despite correct code, prove which code is actually compiled — `dis`/`__code__.co_names`/`co_consts` on the function (a hardcoded literal in co_consts where a global name belongs means the running definition is not the one you edited).

## Verification commands

```bash
# 1) List all rules (must include _result)
snakemake -s modules/<Name>/<Name>.smk --configfile <config>.json --list-rules

# 2) Execute run blocks for real, generate receipts without running tools
python3 run_module.py --test shell -m <Name> -o <scratch-dir>
```

Step 2: the harness auto-creates placeholders for any missing input (parses `MissingInputException`, touches empty files under outdir/test_data/indir only — it refuses to write outside those roots — and retries up to 5 rounds), rewrites `path/to/...` template values from the schema (top-level keys included; infra keys indir/outdir/logdir/ROOT_DIR excluded), tolerates `Required field is empty` as unfilled template, and derives test sample IDs from the module config's `samples`/`pairs` keys. A module whose config carries REAL production paths or `FILL_ME:`-style strings will still fail — that is module config template debt to fix in the module's own `.json`, not a harness gap. Then inspect every generated receipt: `bash -n`, one engine command, 5 thread exports carrying the scheduler values, spec echo marker, dual-write (plain in outdir + timestamped flat in `log/cmd/`), rule logs at `logdir + "/<module>/<rule>.log"`.

```bash
# List all rules (must include _result)
snakemake -s modules/<Name>/<Name>.smk --configfile <config>.json --list-rules

# Check naming coupling
ls modules/<Name>/
python3 -c "import yaml; print(yaml.safe_load(open('modules/<Name>/<Name>.yaml'))['name'])"
grep '<Name>' config/<Workflow>.json | grep -E 'env|Params'

# Check for common violations
grep -n 'shlex.join\|PROC\b\|SAMPLES\b\|def _[a-z]' modules/<Name>/<Name>.smk
grep -n 'open(log_path, "a")' modules/<Name>/<Name>.smk
grep -n 'rule.*_result' modules/<Name>/<Name>.smk

# Check for hardcoded resource paths (must return empty)
grep -n 'or "(/data\|/home)\|or .(/data\|/home)' modules/<Name>/<Name>.smk
grep -n 'default="(/data\|/home)' modules/<Name>/bin/*.py
```
