# Module spec compliance checklist (distilled from `modules/modules.md`)

When user asks to audit or fix a module's spec compliance, check each item below.
Read `modules/modules.md` for the authoritative spec — this file is a checklist for auditing, not a replacement.

## 修改决策原则 (standing preferences)

- **Semantic choices get evidence first**: when a change decides which input form/suffix/parameter is scientifically right (raw vs dedup BAM, one tool mode vs another), verify against primary sources (literature + the installed tool's source) BEFORE changing code, then record the rationale with citations in the module README — never settle it by preserving whatever the old code happened to do.
- **Unify, don't twin-fix**: when two rules/functions duplicate a convention and diverge (the classic cause of "call used .bam, diff used .dedup.bam"), collapse to ONE source of truth (a shared input function the other composes from, or a config layout param like `bam_suffix`) instead of patching both copies. When promoting a standalone script into a module, MOVE it to `modules/<Name>/bin/` as the single implementation and leave a deprecation stub (pointer comment) at the old path so old receipts' readers find it — two live copies of an engine will silently diverge.
- **Docs describe verified reality**: README sections state what the code and installed tool actually do (file names, CLI flags, cleanup behavior) after an executed check — not what upstream documentation or old code claims. Expand domain acronyms at first use (e.g. HSP, NAHR) — users meet them in figures/outputs before they read the methods section, and an unexplained abbreviation reads as a docs gap. Module READMEs carry a 生物学意义 passage closing the §3 算法原理 chapter (fiberbrowser §3.8 form) — modules.md mandates it explicitly (生物学意义段(强制): close the chapter with a 「生物学意义:」 passage or title it 「算法原理与生物学意义」; canonical closing form: modules/fiberseq/nucpos/README.md §3), yet the four-section skeleton headings do not name it, so skeleton-only writing omits it and the gap gets flagged; ground that passage in the source paper's RESULTS text (effect direction, timeframe), not the abstract.
- **Flag conflicts, don't rewrite conclusions in passing**: when fixing one part of a doc surfaces a factual conflict elsewhere (an interpretation line contradicting the source paper), report the conflicting statement with quoted evidence and proposed replacement wording and wait for 口径 confirmation before touching it — a scope-limited fix never silently rewrites conclusion wording.

## Naming coupling (verified: msi, Mutation_report, XenofilteR)

**Rule names never carry the workflow prefix (强制, 2026-12 fiberseq 大扫除)**:
rules are `<module>_<action>` (`censat_run`), never `fiberseq_censat_run`.
Workflow namespacing belongs to the subworkflow import alias
`流程名_原始规则名` (`use rule censat_run from fiberseq_censat as
Fiberseq_censat_run`; wildcard imports: `as Fiberseq_*`, never
`Fiberseq_<module>_*`). Rationale: run.py's `--forcerun`/`--forcerun-downstream`
auto-prefix the module's direct rule name with `流程名_`; a prefixed rule name
stacks into `Fiberseq_fiberseq_*` and rerun-by-rule-name dies. Derived names
follow the rule name and lose the prefix too: `rule_res` args +
`resources.<rule_name>` config keys, `Params.<module>.<rule_name>` sub-blocks,
`setup_logger` names, receipt/plain script basenames, log/benchmark filename
segments. Module-side Params NAMESPACE keys (`Params.fiberseq_<subtool>` in
module templates) and module declaration aliases (`module fiberseq_censat:`)
are NOT rule names and keep their prefix.

| Artifact | Must equal module dir name | Why |
|---|---|---|
| yaml filename | `modules/<Name>/<Name>.yaml` | `sif()` uses yaml stem as `config["env"]` lookup key |
| yaml `name:` field | `name: <Name>` | conda env name, must match for clarity |
| `config["env"]["<Name>"]` | SIF path | `sif("<Name>.yaml")` resolves via `config["env"][stem]` |
| `config["Params"]["<Name>"]` | module params dict | module reads `config.get("Params").get("<Name>")` |
| `.smk` / `.json` / `.schema.json` filenames | `modules/<Name>/<Name>.*` | module discovery, `run_module.py` auto-detects |

**Pitfall**: Renaming the yaml file REQUIRES renaming `config["env"]` key in every `config/<Workflow>.json` that uses the module. `sif()` lookup chain: `config["env"][rule_name]` → `config["env"][yaml_stem]` → `<env_dir>/<rule_name>/<stem>.sif` → `<env_dir>/<module_dir>/<stem>.sif`. A mismatch silently falls through to filesystem lookup and warns.

**Pitfall (rule name ≠ Params key)**: `resources.<rule_name>` keys follow RULE names (`rule_res("function_pseudobulk_go")`), but `Params.<section>` keys follow the MODULE DIR name (`Params.function.pseudobulk_go`). Never read `Params` by rule name — `function_pseudobulk_go.smk` read `Params.function.function_pseudobulk_go.species`, got `""`, and its fail-fast rejected every job while the config held `species: "macaque"`. A module's own `<Name>.json` template + schema + README are the Params contract; if the .smk disagrees with all three, the .smk is wrong. Conversely, when all four agree on a family Params form that differs from the dir-name table (e.g. the fiberseq family's `Params.fiberseq_<subtool>`), keep the family form — renaming breaks every sibling config for no gain. And `rule_res` takes the FULL rule name (`rule_res("<tool>_<action>")`, the spec template form): sibling smks sometimes pass a tool stem (`rule_res("fiberseq_censat")` for rule `fiberseq_censat_run`) and workflow configs carry both key styles, so the miss is silent — defaults apply unnoticed.

## Global area rules (§模块全局区)

Only THREE things allowed after `include: "../common/common.smk"` + config reads:
1. **config 一等字段**: direct reads (`outdir = config.get("outdir", ...)`, `samples = ...`, `Procedure = ...`)
2. **指令派生名**: derived values for parse-time directives (`output:`/`log:`/`threads:`). Variable name = config 原名 (NO abbreviations like `PROC` for `Procedure`)
3. **input functions**: declare/chain input files

VIOLATIONS (grep for these):
- Helper functions in global area (anything that's not an input function)
- `if/else` blocks in global area (ternary `x if c else y` in directives is OK) — and do not ternary-ify a dead coercion to dodge this rule: an `isinstance` str→list fix on a field the schema already pins to `type: list` is defensive noise, delete it (the schema is the guard)
- Config shape assertions/validation (belongs in schema + node.py)
- Abbreviated aliases (`PROC` → use `Procedure`)
- Config globals referenced directly in `run:` blocks (must go through `params:`)

## Flow control and pipeline wiring (§输出决定流程走向, 强制)

Snakemake flows backwards from REGISTERED OUTPUT FILES. Three iron rules:
outputs decide which rules run; inputs only prepare data; an input
function may NEVER gate flow. Judgment test: delete the input fn's
conditional branch — if flow behavior changes, the branch is flow control
and belongs in a targets function or node.py registration instead.
(A `ValueError` naming a missing config key in an input fn is data-prep
fail-fast and fine; rejecting a whole unit TYPE there is flow control —
filter it in the `*_targets` functions.)

"接入流程" checklist — module-level defaults alone do NOT wire a feature
into the pipeline; a user checking `config/<Workflow>.json` will call it
unintegrated. All four must exist:
1. node.py registers the module's output (typically the sentinel
   `<outdir>/<Name>_done`/`enrichment.done` for checkpoint-heavy modules;
   explicit figure outfiles when parse-time knowable) — rules reach the
   flow through `rule <name>_result` / `_done` aggregation targets.
2. `Params.<module-dir-name>` keys for every new knob are present in
   `config/<Workflow>.json` (not only the module's `<Name>.json` template
   + schema).
3. `resources.<rule_name>` entries for every new rule.
4. README documents the knob and its default.

**Two-checkpoint pattern for DAG-time decisions that need runtime stats**
(method selection by per-row significance is the canonical case): a
light discovery checkpoint writes RAW rows; a policy checkpoint takes the
stats files (ora/gsea tables) of ONLY the rows' units as inputs and
annotates rows with a decision column; per-method rules filter rows by
that column and fail fast on a mismatched row. Never give the policy
checkpoint whole-tree stats inputs — the fan-out drags unrelated
trees/units into the DAG and their rules crash or recompute for hours.

**Pitfalls**:
- Engine edits under `bin/*.py` are invisible to snakemake rerun triggers
  (`code` tracks the .smk rule source, not scripts it invokes): after an
  engine change the rule silently does nothing — delete the outputs (or
  `--forcerun`) to re-render.
- `wildcard_constraints` regexes silently veto valid output names — a
  `set="[A-Za-z0-9._-]+"` constraint rejects GMT entry names with spaces
  (Reactome display names) with MissingRuleException for an ABSOLUTE
  target of a rule that plainly exists. Wildcards over human-entered
  names (`{set}`, `{pathway}`) must allow spaces (`[A-Za-z0-9._\- ]+` or
  `[^/]+`); before blaming input functions, diff the failing path against
  the constraints block.
- `run_module.py` real (non-test) runs require `--sdm apptainer` (or
  `--conda-prefix`); without one the harness refuses before snakemake
  starts.
- Snakemake deletes ALL declared outputs of a job that fails mid-way —
  a concurrent engine edit under a running job leaves the output dir
  empty, not half-fresh. Regenerate after the edit settles.
- **Config-gated output lists parse empty but run blocks index them**: a
  config list (e.g. `set_focus.figures`) driving an `output:` list
  comprehension is legal at `[]`, yet any run-block read like
  `output.plots[0]` raises IndexError. Derive the working dir from a
  NON-EMPTY output member (`os.path.dirname(str(output.ora))`) and pass
  an explicit engine sentinel (e.g. `-F none` = tables only) so the
  engine does not fall back to its all-default behavior and re-render
  the figures the config just excluded.

## run: block requirements (§标准模板 + §要点)

| Requirement | Wrong | Correct |
|---|---|---|
| Log init | `open(log_path, "w").close()`（截断，重跑/重试抹掉历史日志） | `open(log_path, "a").close()`（追加，保留历史） |
| Logger | (none) | `rule_logger = setup_logger("<rule_name>", log_file=log_path)` |
| Start marker | (none) | `rule_logger.info(f"Start ... at {current_time}")` |
| Command log | (none) | `rule_logger.info("Executing: " + " ".join(cmd))` |
| Error handling | `except: raise` | `rule_logger.error(...)` + `raise RuntimeError(..., check log file ...)` |
| Shell join | `shlex.join(cmd)` (Python 3.8+) | `" ".join(shlex.quote(str(x)) for x in cmd)` (3.3+) |
| Shebang | `#!/usr/bin/env bash` | `#!/bin/bash` |
| finish marker | `echo "... completed successfully"` in receipt .sh / no finish log | `finally` log line `finished at {end_time} (elapsed {n}s)`, mirrored to the Start line; `start_ts = time.time()` before `try:`; no echo in .sh |
| plain_script | `"<rule>.sh"` | `f"<rule>_{wildcards.sample_id}.sh"` (per-sample rules) |

snakemake 9 的 .smk 解析器不接受**折行的 `benchmark:` 括号表达式**(跨两行的
`(logdir + "..."` `"...")` 报 "Expecting rule keyword ... inside a rule
definition" 且行号指向 run 块内无关语句,极难定位);`benchmark:`/`log:`
路径一律写单行字符串拼接。

Cross-sample rules (no wildcards): the finally finish line drops the sample clause (`<tool> <action> finished at {end_time} (elapsed {n}s)`) and `plain_script` is a fixed `"<rule>.sh"` (one job per rule, no concurrency race). Per-sample arguments for cross-sample commands (joint-call `--sample` dirs etc.) come from the rule's actual input files (e.g. parent dirs of per-sample marker inputs), NOT from a config sample list alone — a config-only list goes empty in standalone runs and the receipt silently loses required args; raise naming the config key when empty.
Tool executables (`Rscript`, `python3`, `samtools`) come from `params: x = Procedure.get("<tool>") or "<tool>"` — never hardcode in the cmd.
Log init is `open(log_path, "a").close()` (append): reruns and retries keep prior runs' log lines — a failed attempt's diagnostics survive the retry, and the current run's boundary is the `Start ...` marker line. Modules still carrying `"w"` truncate history on rerun; flip to `"a"` on next touch.
The `shell()` call uses BARE paths per modules.md §要点9:
`shell(f"bash {plain_script} >> {log_path} 2>&1")` — do NOT wrap the
script/log paths in `shlex.quote` (the spec forbids the wrapper and a
compliance audit flags its presence; when this file and the spec
disagree, the spec wins). Quoting stays INSIDE the written receipt
(`" ".join(shlex.quote(str(x)) for x in cmd)`). Paths carrying
data-derived segments (gene-set names, group names) are protected by
sanitizing the name where the PATH IS COMPOSED (see
`shlex-and-wildcard-patterns.md`), not by quoting the shell() line.
The `resources:` line is the lambda form only —
`mem_mb = lambda wildcards, input, attempt: rule_res("<rule>", input_size=input_size_mb(input), attempt=attempt).get("mem_mb", <default>)`.
There is no `res()` alias (line-wrapped sources of this call read like `res(` at a glance and die with NameError at parse).

plain_script copy defects (audit: `grep -rn 'shutil.copyfile(script, plain_script)' modules/` and
require `os.makedirs(os.path.dirname(plain_script), exist_ok=True)` in the
3-line window before each site): a copy into a per-sample/per-genome subdir
(`outdir/{sample}/x.sh`) dies with Errno 2 at job start when the parent was
never created — the `outdir/<name>.sh` shape survives only because outdir
already exists, so fix the SUBDIR shape first when triaging. Three more
plain_script defects travel with it: a literal placeholder path left in
source (`f"...{wildcards.sample_id}/x.sh"` — the `...` is a literal, not an
ellipsis), a block that CALLS plain_script with no assignment (NameError
fires inside the error path, masking the original failure), and deriving
the dir from a guessed output attribute (`output.tsv` when the output is
named differently → `'OutputFiles' object has no attribute`). Derive
name-agnostically: `os.path.dirname(str(list(output)[0]))`.

params declaration and config-namespace drift (failure signatures: `'Params'
object has no attribute '<x>'`, or `sequence item N: expected str instance,
NoneType found` from a `" ".join(cmd)` — a None reached the command). Two
causes: (1) the run block uses `params.<x>` its own rule's `params:` block
doesn't declare — audit PER RULE segment, never by file-level set difference
(same param name declared in a sibling rule hides the gap); (2) namespace
drift — the smk reads `config.get('bed', {}).get('human', ...)` while the
template carries the same values under `genome.*`/`Params.annovar.*`, or the
smk reads `genome.repeat_bed` while template+schema agree on
`reference.repeat_bed`. Diff the smk's read namespaces against the
template's key layout; fix the drifted side (template when the smk's
namespaces are mutually consistent, the smk read when template AND schema
agree with each other). When appending an entry to an existing `params:`
block, add the trailing comma to the previous single entry — snakemake 9
reports "invalid syntax. Perhaps you forgot a comma?" at the NEXT line.

Logger naming is semantic, not stylistic: `logger` is the GLOBAL snakemake
logger common.smk imports (`from snakemake.logging import logger`). Two
mirror-image defects to hunt when touching a run block:
- `logger = setup_logger(...)` SHADOWS the global logger — rename the
  assignment and all its `logger.info/error` call sites to `rule_logger`.
- a block whose `except`/`finally` calls `rule_logger.error(...)` with no
  `rule_logger = setup_logger(...)` in the same block raises NameError
  INSIDE the error path (or every run, if a finally references it),
  masking the original failure.
Audit: `grep -rn 'logger = setup_logger' modules/ --include='*.smk'` must
be empty; for every block referencing `rule_logger.`, a same-block
`rule_logger = setup_logger(` assignment must exist (a line regex can't
cross blocks — verify per run block).

## Log variable routing (§日志规范)

Rule log PATH SHAPE: per-sample `logdir + "/{sample_id}/{rule}.log"`,
group-level `logdir + "/{module}/{rule}.log"` where `{module}` is the smk's
own directory name (the SUBTOOL dir for C 形态 submodules, e.g.
`logdir + "/cen_read_level/cen_read_level_compare.log"`); `benchmark:`
mirrors the same shape with `.benchmark.tsv`. A flat `logdir +
"/{rule}.log"` skips the module segment and is non-conformant.

Classify logdir fallbacks before "fixing" one: `config.get(k, logdir)`
(or any fallback derived from an already-absolutized variable) is SAFE and
must not be touched — filling the key overrides a good derived value and
changes the log layout. Only literal-relative fallbacks
(`config.get(k, "log")`, `"logs/index"`) leak into the repo root; their
fix is fixture-layer (add the key to the module's .json + .schema.json so
the harness's absolutizer covers it), plus harness-side filling of
schema-declared logdir keys that are absent from the materialized config.

`logdir_combine` is ONLY for mixed modules (per-sample + cross-sample rules together). Per-sample-only modules read `logdir`; pure cross-sample modules also read `logdir` (subworkflow routes it to the `group` segment). A pure cross-sample module reading `logdir_combine` is wrong even though the `or logdir` fallback hides it — and its json template/schema must not carry `logdir_combine` either.

## Engine CLI serialization (§引擎 CLI 吃 config 原生形态)

List-valued config (`species`, `exclude`, ...) must reach the engine as splatted nargs+ args (`"-s", *[str(x) for x in params.species]` with engine `nargs="+"`), never comma-joined strings — `",".join()` + `split(",")` is the banned dict→str→dict round-trip. For zero-or-more lists use engine `nargs="*"` with `default=None` so an explicitly-passed empty flag ≠ an omitted flag (preserving distinct semantics like "keep all" vs "legacy default"); a bare `-e` in the receipt is then the keep-all form. JSON via `json.dumps` is for dict/nested params.

Engine VCF parsing: when building column names from the `#CHROM` header line, strip the leading `#` from the first field — `line.split("\t")` yields the literal `#CHROM` as key 0 and downstream `df["CHROM"]` lookups raise KeyError.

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

A receipt `.sh` stitching 2+ stages (tool call + annotation/conversion + `rm` cleanup) is multi-stage orchestration — collapse it to ONE engine invocation (`python`/`Rscript bin/<engine> ...`). The engine's `main()` orchestrates stages, writes the declared outputs on every exit path, and deletes intermediates. Delete intermediates only AFTER all conversions succeed, so a failed run can retry without rerunning the expensive tool.

Engine CLI args and output filenames must match the INSTALLED tool version's real contract — not docs, READMEs, or the tool's return-value names (return names ≠ file names is a recurring trap). Docs drift from binaries even across patch versions: a flag documented for version X can be absent from the pinned X+1 binary and fatal when passed — verify EACH wired flag against `<tool> --help` in the container, not against the upstream user guide:
- R packages: deparse the installed namespace WITHOUT loading it (loading fails when the env's shared libs are broken): `apptainer exec <sif> Rscript -e 'e<-new.env(); lazyLoad("<lib>/R/<pkg>", envir=e); cat(paste(deparse(e$<fn>), collapse="\n"))'`. List objects with `ls(e, all.names=TRUE)` first (dot-functions are hidden otherwise), then grep deparsed text for `write.table`/file-name literals and function signatures.
- CLI tools: run `<tool> --help` inside the container.

R engines: no `"""...""""` docstrings — that is a syntax error in R; function docs are `#` comment blocks above the function. Never pass `default = character(0)` (or any empty vector) to R `argparse::add_argument` — R argparse generates a Python snippet and an empty default emits bare `default=`, a SyntaxError at parse time; absent optional flags arrive as NULL (gate with `length(x) > 0`).

Engines that build output filenames from DATA VALUES (gene-set names,
pathway names, group names) must sanitize the basename at every
construction site, not only at the save call: names containing `/`
(Reactome "Interferon alpha/beta signaling") split the output path into a
nonexistent directory + truncated filename and ggsave dies with "supply
an existing directory". Sanitizing at the save choke point is not enough
when `dirname()` has already absorbed the split — replace `[/\\:*?"<>|]`
in the name BEFORE joining it to any directory.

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

## 图面验收(墨迹级硬门)

vision 读版面不可靠(会漏报色条压轴标签),验收必须机械化:在绘图引擎里内置
`assert_no_text_overlaps(fig, named_artists)`——逐元素隔离渲染取墨迹掩码,
两元素掩码相交=真重叠,或墨迹触画布边,直接 raise 让规则失败,不出图。
隔离渲染的坑:①只静音**叶子**元素(alpha 置 0),隐藏父级(Axis/Axes)会连带
不渲染子级文本,掩码全空、检测假阴性;②fig.patch 必须保持可见,否则背景
污染掩码;③旋转标签的 AABB 相交是假阳性,只有墨迹掩码相交才算数。
已知版面坑:竖色条的**刻度标签**画在条右侧(不在 cax 宽度内),右边距必须
为它留白;长轴标签的实际墨迹范围要用探针脚本量(打印各元素 ink bbox),
不要按几何心算。墨迹门渲染的是保存前的画布,`bbox_inches="tight"` 只在
savefig 时裁边:布局必须显式留白(subplots_adjust / gridspec rect)让门内
不触边,不能指望保存时的裁剪把贴边的 xlabel 裁"安全"。
图内文本标注的放置模式:按显著性(q 升序)贪心避让(垂直偏移阶梯逐档
试),阶梯用尽即**弃**该标注——不许最后强行放一个相交位置,墨迹门会因此
失败整个规则;同名标注只保留最显著一处;弃者计数写进随图 README。

## Verification commands

```bash
# 1) List all rules (must include _result)
snakemake -s modules/<Name>/<Name>.smk --configfile <config>.json --list-rules

# 2) Execute run blocks for real, generate receipts without running tools
python3 run_module.py --test shell -m <Name> -o <scratch-dir>
```

3) **Regression oracle (when the module wraps a previously-run engine)**: configure the module with the exact inputs of a known reference run and require the metrics TSVs byte-identical to the reference outputs (figure pixel-identical, or the diff source explained). The reference outputs are the regression proof that moving the engine into the module changed nothing.

Step 2: `run_module.py -m <Name>` may resolve to the module's `polygenomes/` variant; pass `--snakefile modules/<Name>/<Name>.smk` to test the module-root snakefile. For C 形态 submodules pass `--snakefile modules/<parent>/<sub>/<Name>.smk`; the harness logs `module inferred from --snakefile: <parent>` and takes the sibling `<Name>.json` as config — expected, not a mis-detection. The harness auto-creates placeholders for any missing input (parses `MissingInputException`, touches empty files under outdir/test_data/indir only — it refuses to write outside those roots — and retries up to 5 rounds), rewrites `path/to/...` template values from the schema (top-level keys included; infra keys indir/outdir/logdir/ROOT_DIR excluded), tolerates `Required field is empty` as unfilled template, and derives test sample IDs from the module config's `samples`/`pairs` keys. A module whose config carries REAL production paths or `FILL_ME:`-style strings will still fail — that is module config template debt to fix in the module's own `.json`, not a harness gap. Then inspect every generated receipt: `bash -n`, one engine command, 5 thread exports carrying the scheduler values, no echo line, dual-write (plain in outdir + timestamped flat in `log/cmd/`), rule logs at `logdir + "/<module>/<rule>.log"`.

```bash
# List all rules (must include _result)
snakemake -s modules/<Name>/<Name>.smk --configfile <config>.json --list-rules

# Check naming coupling
ls modules/<Name>/
python3 -c "import yaml; print(yaml.safe_load(open('modules/<Name>/<Name>.yaml'))['name'])"
grep '<Name>' config/<Workflow>.json | grep -E 'env|Params'

# Check for common violations
grep -n 'shlex.join\|PROC\b\|SAMPLES\b\|def _[a-z]' modules/<Name>/<Name>.smk
grep -n 'open(log_path, "w")' modules/<Name>/<Name>.smk
grep -n 'logger = setup_logger' modules/<Name>/<Name>.smk
grep -n 'rule.*_result' modules/<Name>/<Name>.smk

# Check for hardcoded resource paths (must return empty)
grep -n 'or "(/data\|/home)\|or .(/data\|/home)' modules/<Name>/<Name>.smk
grep -n 'default="(/data\|/home)' modules/<Name>/bin/*.py
```
