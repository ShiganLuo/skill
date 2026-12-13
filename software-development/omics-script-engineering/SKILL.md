---
name: omics-script-engineering
description: Use when building/refactoring/auditing Omics-repo modules or resources (盘点/评估/优化空间). Detailed rules in references/.
version: 1.6.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [python, refactoring, cli, logging, omics, bioinformatics]
    related_skills: [codebase-management, requesting-code-review, simplify-code]
---

# Omics Script Engineering

Write and refactor analysis/download scripts under
`/data/16T/luosg/workflow/Omics` so every script matches the repo's house
style, is fully parameterized, and is runnable from the CLI without editing
source. Start from `templates/script_skeleton.py` for bin scripts, and
`templates/module_skeleton.smk` when creating a whole new module.

## 方案 / Design Proposals (review gate)

When the user asks for a 方案 or improvement design for the Omics pipeline
(资源平衡、流程扩展、架构改进) — especially when they say the output is
for 审核 — the deliverable is a review-ready Chinese markdown design doc
written to the repo `docs/` dir: kebab-case English filename,
`[← 返回 README](../README.md)` header, current-state section grounded in
code you actually read (file + behavior), a problem table, multiple options
with effort/benefit/risk comparison, a recommended phased plan, and
numbered open questions at the end for the reviewer. Do NOT implement code changes until the user approves. The same gate governs FIX plans that fall out of a spec sweep or audit: before touching code or fixtures, send the mechanism chain (the exact file/line that produces the behavior, with the misbehavior explained as a chain), the NAMED fix list (file × change), and any design choices (placeholder values, which layer to fix) each with a recommendation — and state the mechanism explicitly enough that the user can check the reading itself; the recurring failure is executing on a plausible-but-wrong mechanism reading the user then has to catch. When the user approves only PART of the proposal (names one item to land first), implement exactly that item and leave the rest parked for discussion — no opportunistic sweeps. For pipeline resource questions,
`references/resource-allocation.md` maps the current mechanism and tuning
levers.

## When to Use

- Refactoring hard-coded analysis or download scripts under Omics/src/ into
  parameterized CLI tools.
- Downloading public sequencing data (GEO/SRA/ENA) for a test run or
  analysis — use the repo's `src/download` tools per
  `references/public-data-download.md`, into `/data/16T/Data/<project>/`.
- When the user asks to 新建 a module for an analysis: the deliverable is a
  full Snakemake module under `modules/<tool>/` — `<tool>.smk` +
  `<tool>.json` + `<tool>.schema.json` + `<tool>.yaml` (+ `.def` /
  `.dockerfile`), with the analysis script under `modules/<tool>/bin/`.
  EXCEPTION — pilot gate: when the ask is a 尝试/试点 ("create a module to
  try X", "先创建脚本"), the first-round deliverable is ONLY the bin
  script, verified by a synthetic smoke test plus one real-data pilot run
  on real project data; hold the .smk/.json/.schema/.yaml/README
  scaffolding until the user confirms the effect (先创建脚本,等确认效果
  再按照规范创建其他文件). The scaffolding is then written to match the
  confirmed CLI interface, not a speculative one. A planned effect review
  ("先出验证表看效果，再决定进不进论文") gates RESULT ADOPTION, not
  scaffolding — it does NOT trigger the pilot gate; only explicit
  尝试/试点/先创建脚本 phrasing does.
  In this user's vocabulary a request for a module NEVER means a loose
  script under `src/`, even when the reference scripts being merged live
  under `src/common/` — start from `templates/module_skeleton.smk` and
  `references/snakemake-module-wiring.md`.
- Writing a new Python script anywhere in the Omics repo.
- Adding or rewiring Snakemake modules, subworkflows, or node.py output
  registration, or fixing which config holds a reference path (workflow
  order, wiring, config provenance, and per-rule resources gotchas:
  `references/snakemake-module-wiring.md`; building a GTF for an assembly
  with no official annotation: `references/annotation-projection.md`;
  wiring OpenMS TOPP tools into rules: `references/openms-topp-cli-quirks.md`).
- The user asks to parameterize, engineer-harden, or make a script match the
  other scripts' logging and documentation style.
- Writing or refactoring Fiber-seq downstream analysis scripts (which marks
  exist, BED12 block semantics, the SIF env matrix, contig-naming checks,
  per-project data-readiness audit, fiber x scRNA co-localization,
  fiber-pattern clustering / chromatin-state subpopulations): start
  from `references/fiberseq-downstream-analysis.md`; pairwise co-actuation
  / same-fiber co-firing statistics (null models, repeat-locus MAPQ
  vetting): `references/fiberseq-coactuation-analysis.md`. The canonical OUTPUT
  layout contract (post-redesign paths, cross-module config wiring,
  receipt/cmd_dir rules, sv comparison outputs) lives in the companion
  omics-output-layout skill — consult it before touching any Fiberseq path
  or wiring.
- Investigating or modifying the scRNA-seq auto-mode QC/filter loop in
  `modules/scanpy/bin/scRNAseq.py` (why a cluster was removed, misannotated
  flags, whole_cluster deletion, why a cluster came out Unknown/low_quality,
  what feature space the annotator's DEGs used): start from
  `references/scrnaseq-automode-qc.md` for the deletion chain, report-file
  map, skip_te/DEG feature-space notes, and stable grep anchors. Also
  consult it BEFORE (re)wiring any rule that CONSUMES the qc/merge/auto
  h5ads (pseudobulk, advanced): its output-contract table says which
  artifact holds full-gene integer counts — pseudobulk needs BOTH the auto
  file (obs annotations) and the merged file (counts), and a single-file
  wiring silently aggregates the log1p matrix into DESeq2. And when the
  user questions a DELIVERED cluster annotation (is this really cell type
  X / is this too fine-grained): its annotation-granularity section has
  the three-artifact audit recipe (annotation_report specificity folds,
  annotation_audit top_degs + sibling overlap, marker UMAP) and the fix
  path (the scanpy_reannotate in-place override rule — never an auto
  rerun for a rename); its marker-gene-source and evidence-rendering
  sections say which genes a verification figure may show and how to
  render position+negative-evidence labels (cluster dotplot + per-cluster
  mean/pct TSV, not UMAP feature panels).
- Interpreting or debugging scCODA/DA effect tables produced by
  `modules/sccoda/bin/sccoda.py` (version-drifted interval-column schemas,
  shared-constant log2FC rows, credible-with-zero-effect rows):
  `references/pertpy-sccoda-notes.md`.
- Editing Omics-repo documentation only (README rewrites, wording,
  terminology, section renames): these are text work, not engineering —
  see "Documentation-only edits" below.

## Procedure

1. **Survey and reuse before writing — but time-box it to the task's
   weight.** First grep the ENTIRE `modules/` tree (and `src/`) for a rule
   or script that already implements the analysis — an empty stub
   directory can sit beside a fully implemented module under a different
   name, so search by capability keywords, not just by the name you would
   have chosen. Wire existing rules via `module` + `use rule` instead of
   writing   n'ew code; building a duplicate of an
   existing repo module is a worse failure than any style slip. When a
   deliverable still needs a standalone engine because no existing module
   supports the required 口径 (e.g. a custom statistical universe the
   module's fixed-background engine cannot express), name the surveyed
   module(s) and the exact capability gap in the deliverable README — a
   standalone script that shadows a repo module's territory without
   explanation reads as a skipped survey and gets challenged. Then read
   one or two sibling scripts in the target directory and the helpers in
   `src/common/util/` to adopt the exact conventions in use (import
   bootstrap, logger name, CLI shape, README style). Reuse and extend the
   `src/common/util/*` helpers instead of re-implementing their logic
   (`src/` scripts only — module bin scripts copy verbatim, step 4). For
   multi-part features, first write a short plan document with numbered open
   questions — each carrying a RECOMMENDATION default so the user can
   approve the whole plan in one line — and implement only after the user
    answers them. **Scale the survey to the task size**: the full sweep is
    for NEW modules, wiring changes, and merges; a targeted fix inside one
    known file needs only that file plus the governing spec section —
    read, edit, verify, report. An exploration phase that outlasts the
    edit itself is a workflow failure even when the eventual edit is
    correct. When the user references a design/spec defined in an
    EARLIER session ("之前定义的设计"), `session_search` their exact wording
    BEFORE implementing and ship THAT data shape — the recurring failure is
    silently replacing the user's defined shape with a more "flexible" one
    (multi-form inputs, extra optional fields, renamed keys) and reporting
    it as the design being implemented.
2. **`modules/modules.md` is binding for .smk work and
   `subworkflow/subworkflow.md` is binding for subworkflow authoring —
   self-audit against both before reporting done.** The subworkflow doc
   carries the log-routing contract (single-sample module configs get
   `{logdir}/sample`, multi-sample `{logdir}/group`; a module holding BOTH
   rule kinds receives two keys — `logdir` + `logdir_combine` — and its
   multi-sample rules log to `logdir_combine + "/<module>/<rule>.log"`)
   directory) and the chaining rule (downstream `indir` references
   `xxx_config["outdir"]`, never a re-spliced f-string copy of the same
   path; one literal definition per physical path, module-level constants
   for multi-consumer dirs, no forward references). Per-sample inputs have
   TWO sanctioned shapes (modules.md「per-sample 输入的两种形态」): shape A
   `indir`+`bam_suffix`+samples with the module input function splicing
   `{indir}/{sample_id}/{sample_id}{suffix}` (single-layout modules,
   cf. msi/cnvkit/fragment_size), and shape B a `sample_bams`-style
   sample→path dict (cross-layout shared modules, cf. sexcheck) — VALID
   only under three constraints: dict VALUES must be f-strings over the
   upstream config's `outdir` (no bare re-spliced path copies), the
   pointed files must be declared rule outputs (verify the dry-run reason
   shows "Input files updated by another job: <dict BAM>" — an
   undeclared byproduct silently loses the dependency edge), and keys must
   stay pure sample_ids (per-genome layouts put the genome in the VALUE's
   path segment, never a `genome/sample` slash key). Before concluding a
   shape-B wiring "broke the DAG", check node.py still registers the
   module's outputs — a missing outfiles registration makes the module
   silently vanish from the DAG regardless of input shape.
   The items that slip
   most: module granularity
   (one module per tool or atomic analysis step; split when a module holds
   two different executable tools or can't be reused standalone — but see
   the family rule below), the per-rule standard template written out
 verbatim (do NOT factor the log/sh-script/shell boilerplate into a
 shared `_exec_*` helper), output layout under
 `{outdir}/<module>/{sample_id}/`, the `<module>_result` panel rule, the
   module global-area MINIMUM (globals only for config first-class fields,
   parse-time directive-derived names, and input functions — a global whose
   only consumers are params/input functions gets inlined at the read
   sites; the user names and rejects each surplus global individually),
   every config read spelling the FULL nested path
   `config.get("Params", {}).get("<mod>", {}).get("<key>", ...)` at the read
   site — subtree aliases (`rs = config.get("Params", {}).get("rs", {})`
   then `rs.get(...)`) are rejected on sight because they sever the params
   chain,
   the the command-receipt DUAL-WRITE (un-timestamped copy in the rule's outdir +
 timestamped history copy in the FLAT pool `RECEIPT_DIR`): `common.smk`
 defines `OUTDIR_ROOT = config.get("OUTDIR_ROOT") or "output"` and
 `RECEIPT_DIR = os.path.join(OUTDIR_ROOT, "log", "cmd")` (makedirs'd
 once); every subworkflow passes `"OUTDIR_ROOT": outdir` (=
 `Params.workflow.outdir`) into each module config; rules write
 `os.path.join(RECEIPT_DIR, f"<rule>_{wildcards.<key>}_{current_time}.sh")`
 — NO per-key subdirectories, the filename already carries rule+sample+
 timestamp, guard the built path with `os.makedirs(os.path.dirname(script),
 exist_ok=True)` (sample ids can carry `/` in paired-contrast naming like
 `A/B`, which turns the filename into an implicit subdirectory and `open()`
 dies on it), and the backup path is NEVER derived from the module's
 `logdir` (logdir arrives as `<root>/log`, `<root>/log/sample`, or
 `<root>/log/group` depending on the subworkflow, so appending `cmd`
 scatters receipts — logdir-derived helper shapes were user-reverted
 repeatedly until the user specified this exact OUTDIR_ROOT form,
 uppercase name included; treat the convention as fixed), and the
 directory()
   output rule (never write files into another rule's `directory()` output —
   snakemake wipes the whole directory before that rule runs, silently
   deleting whatever an earlier rule put there).
   **Granularity cuts both ways.** Over-splitting is just as wrong as
   bundling: a family of subtools on one toolchain (same language + deps)
   belongs in modules.md layout C — parent `<tool>/` with `<tool>.yaml`,
   family `bin/`, and `<subtool>/` dirs holding `<subtool>.smk` +
   `<subtool>.json`, where EACH `<subtool>.smk` starts
   `include: "../../common/common.smk"` (the openms layout) and uses
   `conda: "../<tool>.yaml"` (quote those paths in the smk) — NOT N
   top-level modules. `sif()` derives its lookup key from the basename's
   stem, so `sif("../<tool>.yaml")` resolves the same env mapping as
   `sif("<tool>.yaml")`. NO per-family shared preamble .smk: each subtool
   .smk is self-contained (its own config extraction and imports) and any
   shared Python helper (e.g. `_require`) is defined ONCE in
   `modules/common/common.smk`, never redefined in every snakefile. Every
   distinct env yaml is another SIF the user must build and register in the
   config `env` map; minimize env count whenever toolchains match (provisioning recipe:
 `references/env-sif-build.md`). A subtool that genuinely needs different deps gets its own `<subtool>.yaml`
   inside its subdir (stem must stay unique). An ad-hoc conclusion-figure
   script's home follows its DATA dependency: a figure consuming another
   step's computed table is that subtool's `_fig` rule beside its `_run`
   rule (BAM-heavy compute split from a styling-only replot; cf. fiberseq
   telocen_norm / epi_drift / idli), never a standalone module. A
   cross-sample `_fig` beside a per-sample `_run` turns the module MIXED:
   `logdir` + `logdir_combine`, fixed `plain_script`, `_result` lists the
   fig outputs, and node.py gates the fig outfiles on the two-group
   derivation (precedent: fiberseq/spacing homotypy, fiberseq/coactuation
   fig). When asked
   where a deliverable script belongs, grep `modules/` first and answer
   with the EXISTING rule names — the port is often already landed and the
   question is about work already done.
3. **Language: code comments and docstrings are ENGLISH**, regardless of the
   conversation language. Docstring shape: one-line summary, parameter and
   return sections, plus a `Usage:` block showing real CLI invocations
   (model: `src/telomere/analyze_telomere.py`).
4. **Import bootstrap, scoped by location.** `Omics/src/<dir>/` scripts
   import the shared helpers as `src.common.util...`:
   ```python
   _SRC_DIR = Path(__file__).resolve().parent.parent.parent
   if str(_SRC_DIR) not in sys.path:
       sys.path.insert(0, str(_SRC_DIR))
   ```
   `Omics/modules/<tool>/bin/` scripts are SELF-CONTAINED (binding rule,
   modules.md 脚本撰写规范 #0, user-specified for module portability): no
   sys.path bootstrap, no `from src.common... import`, no cross-module
   imports — the module directory must run when copied elsewhere
   wholesale. When such a script needs a `src/common/util/` helper
   (`setup_logger`, ...), COPY the function verbatim into the script OR
   into one private helper module under `bin/` (modules.md rule #0
   sanctions 私有 helper files), with provenance in the helper's file-top
   docstring — never inline provenance comments (comment policy); do NOT
   redesign it into a renamed wrapper (`_get_logger`) — the user reverts
   wrappers on sight as ugly. For a family of scripts sharing several
   helpers (layout C `bin/`), keep exactly ONE helper module (e.g.
   `_fiberlib.py`) and import it after the `_BIN_DIR` bootstrap; competing
   parallel copies (a second LogUtil/FiberlibUtil beside the helper) drift
   apart, and a half-finished migration leaves imports pointing at
   whichever copy got renamed last — establish import-graph ground truth
   (grep for `src.common`, misspelled packages, imports of nonexistent
   modules) before assuming the tree runs at all. Re-sync the copy by
   ast-diffing shared function bodies against current `src/common/util/`
   first: docstring-only divergence is safe to absorb (keep the rich
   version), semantic divergence means current src is the behavior
   baseline (scripts still import it) and the copy must match it verbatim
   so the switch is byte-identical. Single-source shared constants there
   too (PlotFormat / VALID_FORMATS format table): a validation tuple
   pasted into every plot script violates the single-source rule.
   Convergence verification: `py_compile`, every CLI `--help` from a
   FOREIGN cwd (path-independence proof), plus one synthetic end-to-end
   run whose expected numbers are hand-computable (e.g. a Fisher p-value
   you can work out on paper).
   The `.smk` layer is exempt (`include: "../common/common.smk"` resolves
   via the ROOT_DIR config). Legacy bin scripts importing src.common
   (fiberseq, DESeq2, arriba) converge on next touch, not in one sweep.
5. **Logging** goes through `setup_logger` from `src/common/util/LogUtil`
   (format `<time> | <level> | <name> | <message>`): `src/` scripts import
   it via the bootstrap; module bin scripts use the verbatim copy (step 4).
   The `-l/--log` path is OPTIONAL: with no path, log to STDOUT only; with
   a path, write that file as well and create its parent directories AT
   THE CALL SITE (the copied `setup_logger` does not mkdir). Pass
   `stream=sys.stdout` — the console handler defaults to stderr. Use a
   module-level `logger = setup_logger("<Name>", stream=sys.stdout)` and
   reconfigure in `main()`. Never hand-roll a second formatter or a
   renamed wrapper around setup_logger.
6. **Parameterize.** Every hardcoded path, condition, threshold, and worker
   count becomes an argparse argument with help text and a sane default.
   Dataset-identity hardcodes (sample/group names, layout tables, exclusion
   lists) are FORBIDDEN outright; **derivable display data is auto-derived,
   not hand-filled** — when a figure's documented口径 states a derivation
   rule (e.g. nearest protein-coding gene of a hotspot cluster ±10 kb),
   implement it against the pipeline's own data sources (GTF, result
   tables) as the DEFAULT, and keep a manual input table only as an
   override knob for pinning individual entries (user correction: "why is
   this not automatic"). The derived rule must reproduce the
   delivered/reference figure's existing annotations before being enabled
   as default. And function decomposition has hard rules
   (main() orchestration-only ~30 lines, stage functions, top-level helpers,
   byte-identical refactor verification): both live in
   `modules/modules.md`「函数化与功能化(强制)」— self-audit script
   refactors against it (canonical example:
   `modules/ReplicationStress/bin/replication_stress_figure.py`).
   Execution protocol for function-split refactors (acceptance bar,
   fixture-golden byte-compare, parallel per-file waves):
   `references/function-split-refactor.md`.
   **Every option carries a short flag next to its long name** (both stay
   valid) - the user types `-f`, `-o`, `-j`, not long forms. When a script
   held several one-off workflows, model them as subcommands sharing a
   common-arguments block; keep the old workflow as an example CLI in the
 docstring and README so nothing becomes unreachable. When a workflow needs
 external reference/user data that does not exist yet, still ship the full
 interface: declare every required path as a config JSON key with a null
 placeholder, raise errors that NAME the JSON key to fill, gate features on
 config `enabled` flags, and write a fill-in checklist doc mapping each key
 to the file and where to get it. Never stall implementation waiting for
 data files — the user fills them in later. **Cross-sample comparison/group
   designs mirror the DESeq2 `group_pairs` block in `config/RNAseq.json`**
   (this user's reference shape): `Params.<mod>.<design>` maps a
   `"{control_group_name}_vs_{experimental_group_name}"` key to
   `{control_group_name, experimental_group_name, control_samples: [...],
   experimental_samples: [...]}`. Sample NAMES only — never encode resolved
   file paths into config or raw.json; the rules resolve each sample's files
   from dir/suffix config keys (`vcf_dir` + `vcf_suffix`, the decoil
   pattern). A hand-filled config block wins; when empty, `run<Workflow>()`
   derives it from the meta group pairs exactly as `runRNAseq` fills
   `Params.DESeq2.group_pairs`, warning when neither source yields entries.
   A two-group `{label: [samples]}` knob (epi_drift/telocen_norm shape)
   derives only from a SINGLE meta contrast — control first, experimental
   second, and that order is SEMANTIC (it defines the ratio/diff direction
   the analysis reports); zero or multiple contrasts fall back to the
   warn+skip, never a guessed pick.
   Non-pair group consumers take `sample_params.sample_groups` —
   propagation path and the engine JSON shape:
   `references/meta-group-design-separation.md`.
   When the user points at an in-repo block as the model ("like the X design
   in config/Y"), replicate its shape AND its fill flow (who writes it, what
   is derived where), not just its keys.
7. **Robustness defaults** for batch/download work: retries with exponential
   backoff per unit of work; atomic writes (temp file + `os.replace`);
   skip-existing by default with an `--overwrite` escape; `--dry-run` that
   logs the full plan; failed items collected to a `*_failed.txt` list with a
   nonzero exit code; parallelism via `ThreadPoolExecutor` + `as_completed`
   with one connection per worker (FTP/DB sessions are not thread-safe).
8. **Docs:** add an English section to the directory `README.md` (purpose,
   options, outputs, example commands, and the CLI equivalent of any removed
   hard-coded workflow). Keep existing README content intact. For MODULE
directories the README instead follows `modules/modules.md`「模块
   README.md」: four sections 怎么跑→怎么读→怎么算→参考文献 (Chinese,
   model `modules/fiberbrowser/README.md`), the 参数表 complete against the
   engine argparse, and the 算法原理 section carrying DETAILED derivations
   (formulas, decision rules, thresholds — user: 算法细节要详细一些);
   algorithm rules and figure-element semantics stay in their separate
   sections per that spec. The 算法原理 chapter CLOSES with a 生物学意义
   subsection and every paper-derived claim/论文值 is verified against the
   source paper's results text — a module README missing 生物学意义 is a
   defect the user flags (`references/documentation-conventions.md`). Figure-element semantics and 看图要点 derive from
   the PLOT CODE, never from the rendered figure (degenerate boxplots, x-fold
   overlapped points, and lying axis labels are invisible in pixels) — the
   verification procedure and the misreading-surface checklist are in
   `references/documentation-conventions.md`. Statistical-analysis modules additionally carry
   统计口径 definitions and 适用条件与局限 inside 算法原理 — power limits,
   dependence between tests, and what significance does NOT imply —
   because every figure statistic's meaning and citation gets interrogated. Placeholder
   templates alone are NOT sufficient documentation — the README must carry
   the REAL commands actually run: a table of every input file with its full
   absolute path (genomes, annotation files), the installed output paths,
   the full config JSON used, the one-command workflow invocation, and the
   expanded per-rule commands with real paths beside it. A reader must be
   able to reproduce the deliverable from the README alone.
9. **Verify end-to-end before reporting:** `py_compile`, every subcommand's
   `--help`, `--dry-run` on small synthetic inputs, then at least one real
   execution/transfer, the failure path (check exit code and the failed-list
   file), and a skip-existing rerun. For behavior-preserving refactors the gate is
   stricter: run the engine on real data BEFORE editing to lock a baseline,
   byte-compare every product after (tables AND figures), and diff the
   generated receipts modulo the run dir — identical receipts prove a
   config-read/structure refactor changed no parameter semantics
   (modules.md「测试模式」; the fixture-adjusted comparison target is the
   pre-edit baseline, not last month's deliverable). Synthetic-fixture
   golden protocol for bin-engine splits and bug fixes:
   `references/function-split-refactor.md`. If the default interpreter lacks
   dependencies, first look for an existing interpreter that has them (e.g.
      the conda base env) before building a throwaway venv in the Hermes
      scratch dir; then run the checks there — probe the envs concretely:
      `for p in ~/miniforge3/envs/*/bin/python; do env -u PYTHONPATH $p -c 'import <deps>' && echo $p; done`
      (unset PYTHONPATH: the agent runtime leaks its own venv site-packages
      into every probe and fabricates `cannot import name '_imaging'`-style
      ImportErrors in healthy conda envs, sending you hunting for broken PIL
      installs that are fine). For plotting modules (pygenometracks / deeptools / matplotlib engines) the module's own SIF is that interpreter: run the engine and its parser unit tests under `apptainer exec <module>.sif python ...` with synthetic-input fixtures — recipe in `references/plot-module-verification.md`. For pipeline work, also verify
   the wiring: build a scratch harness that runs every new CLI against tiny
   synthetic fixtures (assert each declared output file exists), then
   generate `raw.json` by calling the repo's `run<Workflow>()` registration
   function programmatically and require a clean `snakemake -n` DAG build
   (see `references/snakemake-module-wiring.md`). Run the harness over
 SEVERAL config variants (method switches, optional-output flags on/off) —
 conditional output declarations and per-method branches only parse under
 the variants that enable them. A quick one-module DAG probe needs no
 harness: run snakemake directly on the module smk with a scratch config,
 targeting the `<module>_result` panel via `-R <module>_result` or
 explicit file targets — modules define no `all` rule, so a bare run
 targets only the first rule. **Config-GATED rules (enabled flags + a
 compare/design list) never enter the default test DAG**, so a plain
 `--test` pass proves nothing about them: copy the generated test
 `raw.json`, flip the gate on (`Params.<mod>.<counter>.<analysis>
 .enabled=true` plus a valid compare entry), append the outfiles
 targets node.py registers for the enabled branch, and `snakemake
 --dry-run` on the copy — then read the gated job's `input:` line to
 confirm it consumes the intended upstream artifact. In the final report, separate FIXED from
   VERIFIED: name the verification method behind each fix and list what
   remains unverified (blocked on data or a missing env package) instead of
   implying full validation. After a wiring/config change, rerun
       `run.py -w <workflow> --test` (smk env on PATH; `--test [dag|shell]`,
       the workflow goes in `-w`, never as the `--test` value) as the regression gate —
       it exercises meta parsing, node.py registration, and the DAG in one
       command, and a FAIL there is a real regression, not test-harness noise.
       A cross-workflow config propagation (shared-module behavior change
       applied to every consumer's config/wiring) is gate-able by these
       per-workflow test runs ALONE — real-data reruns are opt-in, only for
       behavior changes the user asks to see validated on real data.
       Run the harness with cwd in scratch and `-o <scratch dir>`: it RMTREEs
       `{cwd}/test` to regenerate fixtures and will silently destroy the repo's
       checked-in `test/data/` slices if invoked from the repo root. When a
       suite run (`--test all`) reports failures, attribute them with a BASELINE
       comparison instead of assuming: `git worktree add <scratch> <pre-change
       boundary>` and run the identical suite there, then compare pass/fail
       SETS and failure root causes. A failure identical at the baseline is
       pre-existing and not a regression you caused — but fixture gaps (missing
       placeholder inputs, unresolvable organism in the test meta, test-env sif
       mappings) are TEST DATA, not product defects: fix them yourself as part of
       running the suite — never ask the user or report them as blockers
       ("都是测试数据,你不会修吗") — and fix product-code failures only when your
       change made them fail or made them fail differently, and say so in the report.
       **Module-scope sweep.** `run.py -w all --test` chains the workflow suite;
         module units run one at a time via `run_module.py -m <module> --test`
         (or `--snakefile modules/<dir>/<stem>.smk`; `--test` takes dag|shell —
         there is NO `--test all` sweep, enumerate `modules/**/*.smk` yourself)
         and exits non-zero on any failure. Modules carry no fixed inputs, so the
       pass/fail contract is: config loads + schema-validates ("Required field is
       empty" on a fill-in template json is NOT a failure), targets expand, wrapper
       + module parse, and the DAG builds as far as placeholders allow — DAG stops
       on missing inputs, input-function errors, unbound non-sample wildcards, or
       config-gated `_require` checks are PASSES; parse errors, wiring errors, and
       wrong config key names are FAILURES. Test paths are injected via
       `SchemaValidator.generate_test_paths` (the same generator `run.py --test`
       uses): keep the harness's indir/outdir/logdir overrides and fill only nested
       fields (genome.fasta, index prefixes) with `assests/test/data` placeholders.
10. **Deliver through the module; keep the reference database clean.** Once a
   module exists, every execution of its logic goes through module rules —
   never hand-run its inner scripts to produce or patch deliverables, not
   even a just-added   fixup step (change the rule and re-run it;
   `--forcerun` when mtime triggers would skip it). EXCEPTION — existing-data
   re-rendering: when every input already exists (counts matrices, merged
   tables, prior-run results) and the work is only a figure/table, enter via
   `run_module.py -m <Module> --config <cfg>` or the engine script directly —
   NEVER the subworkflow DAG: its deleted `temp` intermediates make it
   rebuild the entire upstream chain for a downstream-only ask (entry-selection
   rules: `references/target-execution-control.md`). A third sanctioned
   entry covers a NEW unit previewed before its design is adopted (e.g. a
   subcluster split): subset/relabel IN MEMORY and compose the module's own
   functions + engine scripts, laying products out in the standard unit
   layout so the downstream chain consumes them unchanged — never rewrite
   delivered h5ads or redefine an existing label (that invalidates every
   number mined from the redefined unit); ship the driver, the runner .sh
   and a provenance.json under `<unit>/scripts/`, and state the promotion
   path (override rule + module wiring + chain rerun) if adopted. `/data/16T/Database` is
   reference-ONLY: the module's `outdir` points at a work directory (e.g.
   `output/<module>/<case>/`), and only final reference artifacts
   (fasta/fai/gtf/bed) are copied into `Database/Reference/...` and
   registered in the workflow config; logs, generated wrapper .sh, PAFs,
   intermediate GFF3, tool indexes, and `.snakemake/` stay in the work dir.
   Prove any one-command-reproducibility claim by re-running the whole
   module in a fresh directory and byte-comparing (`cmp`) its products
   against the delivered artifacts. Downloaded/derived reference
   resources land in `Database/Reference/<species>/<source>/<assembly>/`
   with a `README.md` recording source URLs, processing, consumer config
   key, verification, and semantic boundaries, plus the raw file, the
   processed product, and the rebuild script in the SAME dir. Verify a
   downloaded VCF beyond byte size: required INFO field present in DATA
   rows, index region-query works, and the real consumer tool accepts it
   (contig naming or INFO mismatches pass `ls -la` and die at job start).
    Acquisition workflow, network fallbacks, known resource landscape, and
    rebuild recipes: `references/reference-resource-integration.md`.
   - **Local-first + integrity**: search `/data/16T/Database` before fetching
   (the user often already has the file); verify byte size vs source
   Content-Length and treat bcftools' `No BGZF EOF marker` warning as FATAL
   (a truncated bgzip serves early records and only dies at the offset,
   minutes into a build). A dead canonical host (DNS NXDOMAIN) does not mean
   the data is gone — find the continuation mirror before concluding "no
   public resource exists".
   - Verified snakemake conditional-IO and CNVkit batch semantics (empty-list
   outputs, bare-string required inputs, flat `--output-dir` + dual-glob
   relocation, `-n` pooling vs per-pair scheduling, `-r`/`-n` exclusivity):
   `references/snakemake-conditional-io.md`.
   Config placement follows semantic ownership: assembly-bound
   resources (population AF libraries, access BEDs) in
   `genome.references.<assembly>`, cohort/lab properties (self-built PON) in
   `Params.<tool>`, so a genome switch never strands a stale foreign-species
   path.

## Report & Analysis Deliverable Conventions

**Report modules aggregate, never produce.** Analysis products (figures,
intersection tables) are computed by upstream/standalone modules and consumed
by the report via optional dir args (e.g. `--venn-dir`); an empty dir arg skips
the corresponding slides/sections. When a report generator computes its own
results, extract that production into its own module — pattern and wiring
rules in `references/module-splitting-pattern.md`.

**Output artifact contracts.** When a module transforms a pipeline
artifact (a counts h5ad, a merged table), its PRIMARY output must mirror the
replaced file's structural contract exactly — same shape, obs/var columns
and dtypes, same layers and keys, same X↔layers relationship — so
 downstream consumers switch files with zero code changes (a corrected
merged.h5ad is obs/var/layers-identical to merged.h5ad with X =
`layers["counts"]` = corrected counts). Analysis extras (annotations,
embeddings, provenance, uncorrected counts) belong in a SECOND artifact,
never baked into the replacement's shape. Verify the mirror with
`obs.equals`/`var.equals` against the template plus layer-key and dtype
checks; an analysis-shaped primary output forces a derived-contract
rebuild and a user correction.

Standing rules for matplotlib report figures: `references/report-figures.md`
+ `references/image-formats-rollout.md` (output wiring). Ad-hoc analysis
deliverables (figures / methods doc / repo scripts, layered-discussion
protocol): `references/ad-hoc-analysis-deliverables.md`. Analysis/classification
design documents (写作构思, layered engineering-shaped design docs for user
review): `references/analysis-design-docs.md`.

## Documentation-Only Edits

Budget, house style, and the entry-point-documentation exception:
`references/documentation-conventions.md`.

## Workflow meta TSV Preparation

Depth lives in `references/meta-tsv-preparation.md` — consult it when
filling or editing a workflow meta TSV from a data delivery (canonical
header/column rules, design semantics, parser-based verification).
Public-archive (GEO/SRA/ENA) acquisition and its download meta:
`references/public-data-download.md`.

## Pitfalls

Full incident-derived pitfalls live in `references/pitfalls-*.md` (one file
per theme, loaded when the trigger applies). New lessons go to the matching
reference file, NOT appended here — this index stays compact. When a
reference file exceeds ~30 bullets or a new theme emerges, split again.

- **容器/环境与外部工具运行时** (`references/pitfalls-container-env.md`, 16 条): SIF 解析与 exit-255、bind/TMPDIR、BLAS 线程、工具 CLI 怪癖、参考库路径移动
- **Git 推送与多会话共享树** (`references/pitfalls-git-multi-session.md`, 8 条): 「推送所有修改」语义、ssh key、并发会话脏树、stale-write 防覆盖门、回滚指令、patch 失配;仓库级 git 操作深度(推送流程、历史改写、子模块)见 `references/git-workflow.md`
- **Snakemake 规则语义与模块接线** (`references/pitfalls-snakemake-wiring.md`): IO 函数、wildcard 一致性、parse-time 求值、四层改动、规范模板同步、缓存与输出删除语义、node.py 注册、subworkflow 接入
- **测试与验收门槛** (`references/pitfalls-testing-gates.md`, 16 条): smoke test 陷阱、dry-run、test mode 语义、部分输出、合规审查、收敛门槛、图件内容级字节锁定、精度变更型优化的容差门槛、双分支等价探针
- **Config 与 Schema 同步** (`references/pitfalls-config-schema.md`, 6 条): 模板与物化两处同步、schema 双向静默漂移、enum 只在 CLI 路径生效、显示名一致性;字段 `type` 声明规范见 `references/module-schema-conventions.md`(validator 与 CLI caster 行为)
- **任务边界与交互** (`references/pitfalls-task-boundaries.md`, 8 条): 仓库红线目录、方案只出方案、机械改动不加戏、回复重量匹配、完整指令不复问、数据源用流程既有派生、统计口径来源
- **数据解析与脚本正确性** (`references/pitfalls-data-parsing.md`, 17 条): pandas 陷阱、cigartuples、分隔符探测、RepeatMasker 解析、等价性证明、向量化;工具输出→表格提取器的静默失败类见 `references/metric-parser-pitfalls.md`(qc_summary 式聚合器、报告表格构建器)
- **报告/图件/PPT 交付** (`references/pitfalls-deliverables.md`, 7 条): 生成物改生成器不改成品、pptx 结构手术、参考图复刻、CLI 参数顺序
- **Shell 会话与迁移** (`references/pitfalls-shell-session.md`, 1 条): cwd 被删后 persistent shell 全部命令报错
