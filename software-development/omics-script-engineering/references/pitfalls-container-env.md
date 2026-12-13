# 容器/环境与外部工具运行时

Trigger: wiring any container/SIF, apptainer exit-255, tool CLI quirks, reference DB paths.

- `run_module.py --test dag` needs the smk env on PATH
  (`~/miniforge3/envs/smk/bin`) and its harness does NOT supply non-sample
  wildcards: fibertools_analysis hits a pre-existing `No values given for
  wildcard 'hap'` at DAG build (verified identical at baseline) — an
  unbound non-sample wildcard at test time is a harness gap, not a wiring
  regression; judge changes by baseline comparison, never by that error alone.

- argparse short-flag collisions are scoped per PARSER, not per script: when
  a common-arguments block is added to every subparser, its shorts must not
  clash with each subcommand's own options. Reserve uppercase shorts for
  generic options (`-T` timeout, `-P` password) so mode-specific ones keep
  natural lowercase (`-t` table, `-p` pattern, `-f` file).

- Dependency/install documentation stays LEAN: one recommended install path
  plus a link to the upstream INSTALL doc, and only the gotchas that change
  the outcome (packages that must be installed together, PATH precedence).
  Do not enumerate alternative install methods or a menu of fixes — verbose
  env docs get cut back every time.

- Proteomics/OpenMS module pitfalls (flag probing before wiring,
  chemistry detection from data, CometAdapter label-mod degradation,
  subset-mzML validation, mzML indexing): `references/proteomics-ms-pitfalls.md`.

- Snakemake `threads` constrains NOTHING inside the process — BLAS/OpenMP,
  numba/pynndescent, and UMAP each spawn threads for all cores (a scanpy_auto
  job declared at 4 threads was observed with 645 OS threads). Generated
  shell wrappers must export OMP_NUM_THREADS / OPENBLAS_NUM_THREADS /
  MKL_NUM_THREADS / NUMBA_NUM_THREADS / VECLIB_MAXIMUM_THREADS from the
  run-block `threads` variable (JSON `resources` -> `rule_res` -> rule
  threads, scheduler-scaled) — the value is injected at script generation,
  never hardcoded. Claim threads matching real parallelism (~12 for
  scanpy_auto/advanced; numba kNN/harmony scale to ~12-16 then flatten).

- A missing `sif()` env-map entry fails at rule START with apptainer exit
  255 and ZERO tool output (`could not open image
  .../env/<basename(workflow.basedir)>/<stem>.sif`): the fallback composes
  the path from the workflow base dir (usually `subworkflow/`), never the
  module dir — a module included via `use rule * from <m> as <P>_*` points
  at `<env_dir>/subworkflow/<m>.sif` which does not exist, and the
  .snakemake log shows repeated restarts with `message: None`. Every
  `container: sif("<x>.yaml")` stem a subworkflow's modules use needs an
  EXPLICIT `env["<stem>"] = "<env_dir>/<m>/<m>.sif"` entry in the workflow
  config AND the materialized run config (same gap hit deeptools, decoil,
  and centromere); probe each new SIF with `apptainer exec <sif> <tool>
  --version` before wiring. `sif()` keys on the yaml's BASENAME stem only,
  so `sif("../samtools/samtools.yaml")` and `sif("samtools.yaml")` need the
  same `env["samtools"]` entry — sweep the included module tree's sif()
  stems against the config env map once
  (`grep -rhoE 'sif\("[^"]+"\)' <modules> | basename | sort -u`) instead of
  discovering them one failed job at a time. On any exit-255, grep the job
  log for the actual sif path and `test -e` it BEFORE debugging the tool
  inside the container.

- A rule's container must carry the binary its script's FIRST command
  invokes, not just the ancillary ones: a rule that runs a toolchain
  primary (`ft fire --extract`) followed by sort/bgzip/tabix needs the
  toolchain's OWN container — a samtools/htslib container has the
  ancillaries but not the primary and dies instantly with `<tool>:
  command not found`. When a rule mixes binaries from two envs, either
  point it at the env that has ALL of them (verify with `apptainer exec
  <sif> which <cmd1> <cmd2> ...`) or split the rule. Same check when a
  module rule's conda/container pair looks inconsistent with its sibling
  rules in the same file — the odd one out is usually a copy-paste relic.

- CNVkit `batch` reference semantics fix the rule granularity: every file
  after `--normal/-n` in ONE invocation is pooled into a single shared
  reference, so a pooled/baseline run (panel of normals) is one command
  with all normals, while per-pair tumor/normal analysis CANNOT share a
  command — wire it as a wildcard rule invoking
  `cnvkit batch <tumor.bam> -n <matched_normal.bam>` once per pair (the
  wildcard gives one independent job per pair; no command pools them).
  A bare `-n` with no files builds a flat reference (the no-control
  fallback); `-r/--reference` and `-n` are mutually exclusive (batch exits
  early if both are given), and the same file may legally appear as both
  tumor and normal. This user's taxonomy: 基线模式 = pooled panel of
  normals; 对照/配对模式 = per-pair matched normal.

- Ad-hoc runs of the repo's env containers (`/data/16T/Database/env/<tool>/<tool>.sif`) need `apptainer exec --bind /data/16T:/data/16T ...` — default binds (CWD, $HOME, /tmp) do not cover /data, so the tool reports "No such file or directory" for files that exist on the host. Use the explicit src:dst form, not a bare `--bind /data/16T`: the bare form starts the container yet in-container opens of /data files can still fail with errno 2 (h5py FileNotFoundError) until the explicit mapping is given. Shell redirection (`>`/`>>`) is evaluated by the HOST shell before the container starts — redirecting into a container-only path (e.g. a bind target like `/scratch`) fails instantly and the tool never runs; log/output redirects must use host paths. `apptainer exec` also
 inherits the host's CONDA_* environment variables, and the container's
 bash startup then runs `conda shell.posix activate base` against a
 conda that does not exist inside — a full conda ERROR REPORT traceback
 prints while the actual script runs on unaffected: grep the output for
 the script's own log lines before treating the run as failed (or
 prefix `env -u CONDA_DEFAULT_ENV -u CONDA_EXE -u CONDA_SHLVL` to
 silence it). Host `PYTHONPATH` (e.g. an agent venv) leaks the same way
 but FAILS HARD: container python imports host packages of a different
 version and dies on binary extensions (`ImportError: cannot import
 name '_imaging' from 'PIL'`), so run container python with
 `--cleanenv` (re-add what the tool needs via `--env`) or
 `env -u PYTHONPATH`.

- Tools that create scratch dirs in $CWD (RepeatMasker's `createTempDir`
  builds `$CWD/RM_<pid>.<date>` and only falls back to `-dir` when mkdir in
  CWD FAILS) leak them into the snakemake workdir — the container's CWD is
  the workflow output root, and a cleanup that only sweeps the `-dir` tree
  never reaches them. Run such tools with `cwd=<tmp_dir>` via the repo's
  `_run_cmd(cmd, cwd=...)` so the scratch is born inside a
  TemporaryDirectory and vanishes on exit; resolve input paths to ABSOLUTE
  first (the tool resolves them against ITS CWD, not the caller's).

- When GitHub source/docs must be read and raw.githubusercontent.com
  resets, fetch the same bytes from api.github.com/repos/<owner>/<repo>/contents/<path>
  with Accept set to application/vnd.github.raw; list a repo tree via
  git/trees/<ref> plus recursive=1 — the API host is routable when the raw
  host is not.

- Before copying example flags of an external tool into a rule, read the
  tool's own CLI definition for flag interactions — mutually exclusive
  options that silently replace the default analysis mode (e.g. a fraction
  threshold that cancels an FDR calculation) change what the outputs mean
  without any error. Flag NAMES drift too (`-u`/`-a`, not
  `-unmapped`/`-coverage`); build the command from the tool's `-h` output,
  never from memory of a different version. For BEHAVIORAL semantics
  beyond flag names (does `-n` pool every file it receives? are two
  options mutually exclusive?), read the tool's installed source inside
  the container — `python -c 'import x; print(x.__file__)'` locates the
  package; `inspect.getsource` can fail when sources are stripped, so
  grep the installed `.py` files directly.

- Rule resources use `rule_res("<key>")` (merge `default` < `[key]`;
  mechanics in `references/snakemake-module-wiring.md`; current extended
  mechanism incl. scale/clamp/caps: `references/resource-allocation.md`).
  Two standing
  rules: (1) ONE shared definition per key — the normal and polygenomes
  variants of the same rule consume the SAME entry; never split keys or
  seed per-variant entries, and when their fallback numbers disagree the
  NORMAL variant's numbers win (user's spec: "不用区分字条目...自然消费同一套资源定义").
  (2) The `.get("x", N)` fallback is consulted only when NEITHER
  `resources.default` nor `resources[key]` carries the key — with a
  `default` block present, converting a literal `threads: N` to
  `rule_res(...)` without seeding an entry silently runs the rule at the
  default (e.g. 2 threads); always seed the entry from the old literal in
  the same change. (3) A `<module>_result` pure-aggregation panel rule (an
  `input:` collecting deliverables, no run/shell body) declares NO
  `threads:`/`resources:` — it does no work; strip such entries on sight.

- Dfam FamDB HDF5 (`dfam*.h5`) species libraries need no famdb toolchain —
  read it with h5py directly (already in the sv env): families live under
  `Families/DF/**` with ALL metadata in group attrs (`name`, `consensus`,
  `repeat_type/subtype`, `clades` taxid array, `taxa_thresholds`
  per-taxon rows, `buffer_stages`); select a family for a species when the
  taxid appears in `clades` or `taxa_thresholds`, and emit RepeatMasker
  `-lib`-ready headers in FamDB's curated convention
  `NAME#TYPE/SUBTYPE @Clade [S:stages th,th+5]` so species cutoffs apply
  (reference impl: `modules/sv/bin/utils/famdb.py`). Verify a generated
  library END-TO-END by masking a consensus fragment taken from the
  library itself — self-match must annotate with correct coordinates.

- When the rule's real container is unusable (empty SIF — env never
  installed, `ls /opt/conda/envs/` is empty inside — or the tool is absent),
  verify the SCRIPT FRAMEWORK anyway with a stub executable: write a tiny
  bash/python fake under the scratch dir that parses `-i`/`-o` and copies,
  point the module's `Procedure.<tool>` config key at it, and run the rule
  without `--sdm`. That proves receipt dual-write, log-header integrity,
  and error handling end-to-end while the env rebuild is tracked as a
  separate flagged task. A stub that reads `/dev/stdin` blocks forever —
  make it consume only named files. Flag the broken SIF in the report; do
  not silently rebuild envs mid-task.

- Reference-library files MOVE between Database subdirs (an env-dir data
  file relocated under Database/Reference/) while node.py fallbacks and
  generated raw.json instances keep the OLD absolute path — the consumer
  fails with "Could not find user specified library" only when the rule
  next runs, long after the move. When a data-file path fails to resolve,
  `find /data/16T/Database -name '<basename>'` for the new location and fix
  BOTH the node.py fallback AND the live raw.json in the same change — and
  prefer pointing configs at Database/Reference/ (data's stable home), not
  Database/env/ (env-build debris that gets rebuilt).
