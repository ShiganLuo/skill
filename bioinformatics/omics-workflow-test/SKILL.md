---
name: omics-workflow-test
description: Run dry-run tests for Omics Snakemake workflows via run.py --test
---

# When to use

- User asks to test Omics workflows
- User wants to verify DAG resolution without executing rules
- User wants to add a new workflow and needs to validate it

# How to run tests

```bash
cd /data/16T/luosg/workflow/Omics   # checkout may differ; run.py lives at the Omics root

# snakemake is NOT on the default PATH — it lives in the miniforge `smk` env
export PATH=/home/luosg/miniforge3/envs/smk/bin:$PATH

# --test takes a MODE ('dag' or 'shell'), NOT a workflow name.
# Workflows are selected with -w (one or more).
python run.py --test dag -w RNAseq
python run.py --test dag -w CoCulture Mutation

# Test all registered workflows
python run.py --test dag -w all

# Specify output directory
python run.py --test dag -w RNAseq -o /some/path   # output goes to /some/path/test/
```

# Module-level tests (run_module.py --test)

Repo gate after editing any module (modules.md): `run_module.py --test dag`
(fast) and `--test shell` (strict: executes every run block, writes a
per-rule receipt `.sh` per job, executes no tools).

```bash
cd /data/16T/luosg/workflow/Omics
# run_module needs pandas -> miniforge python; snakemake from the smk env
env -u PYTHONPATH PATH=/home/luosg/miniforge3/envs/smk/bin:$PATH \
  /home/luosg/miniforge3/bin/python run_module.py \
  -m <group>/<module> --snakefile modules/<group>/<module>/<module>.smk \
  --test dag          # then --test shell
```

`--snakefile` pins the entry for nested modules (`-m function/x`). Shell
mode exports `OMICS_SCRIPT_ONLY=1`: run blocks execute, tool commands are
only written to `log/cmd/*.sh` receipts plus a plain copy next to the
declared output; `script_only_touch` creates MISSING outputs only and
registers them in `log/cmd/.script_only_placeholders`, deleted with the
registered files at run end.

Full-receipt coverage procedure (default fixtures reach only 1–2 rules):
list every rule's declared output, then loop `--target <output>` one per
rule (each run is seconds); afterwards inventory `log/cmd/*.sh` and map
each receipt back to its rule until every rule is represented. To
exercise CONTENT-parsing input functions (alias reuse maps, chain-row
lookups) see the forceall pitfall below.

# Scoped real execution ("only run rule family X, touch nothing else")

When the user asks for a real (non-test) run of one rule family only:

1. Snapshot a baseline first: md5 of the target family's files AND mtime of
   every unrelated rule output the targets depend on (gsea.csv / ora.tsv /
   DEG tables …). Skip this and you cannot prove scope afterwards.
2. Run snakemake with explicit targets (one per product, built from the
   module's index/manifest where one exists),
   `--forcerun <rule> <rule> …` naming ONLY the allowed rules, and
   `--rerun-triggers=mtime` so code changes never drag upstream rules in.
3. Verify scope in three ways: the log's `(Rule: …)` distribution contains
   only allowed rules; the unrelated-output mtime baseline is byte-unchanged
   (0 touched); product counts reconcile against the index.
4. Read the generated receipts: a newly wired CLI flag that is MISSING from
   the executed command means an input function returned an empty list —
   usually a config path that silently fell back to another root (e.g.
   `cfg.get("root") or indir`). A silent empty list degrades the feature to
   "off" with exit 0; only the receipt reveals it.

# Architecture

```
run.py
  ├── setup_test_args()      # configure test mode args
  ├── setup_normal_args()    # validate normal mode args
  ├── execute_workflows()    # build + run snakemake commands
  └── print_test_summary()   # PASS/FAIL report

src/common/SchemaValidator.py
  ├── load(path)             # load single schema file
  ├── load_workflow(name)    # load config/<name>.schema.json
  ├── get_path_fields()      # return path-type fields from loaded schema
  ├── validate(config)       # check required/nullable/type
  └── generate_test_paths()  # create touch files, return {key: abs_path}

config/<Workflow>.schema.json  # per-workflow schema (mirrors config structure)
assests/test/                  # test resources
```

# Per-workflow schema design

Each workflow has its own `config/<wf>.schema.json` that mirrors the config structure:

```json
{
  "ROOT_DIR": {"type": "str", "path": "dir", "required": true, "nullable": false},
  "indir": {"type": "str", "path": "dir", "required": true, "nullable": false},
  "genome": {
    "fasta": {"type": "str", "path": "file", "nullable": true, "required": false},
    "gtf": {"type": "str", "path": "file", "nullable": true, "required": false}
  }
}
```

No inheritance, no merging, no override mechanism. Each workflow is self-contained.

# Path injection flow

1. `setup_test_args` sets `sv._schema_dir` to config directory, calls `generate_test_paths()` → `args._test_base_paths`
2. `execute_workflows` per-workflow: recursive `_inject()` walks ENTIRE config dict

```python
def _is_path(val):
    if val is None: return True
    if not isinstance(val, str): return False
    if "/" in val: return True
    return False

def _inject(cfg, prefix, wf_extra):
    """Recursively inject test paths for ALL path-like fields."""
    for field, val in cfg.items():
        dotted = f"{prefix}.{field}" if prefix else field
        if isinstance(val, dict):
            _inject(val, dotted, wf_extra)
        elif _is_path(val):
            wf_extra[dotted] = base_paths.get(dotted, _make_test_path(field, test_data, genome))

# Per-workflow:
wf_extra = {}
_inject(workflow_config, "", wf_extra)
```

**Why recursive:** Handles ALL nesting (top-level, genome.*, genome.GRCm39.*, Params.*, Procedure.*) without manual flat-vs-nested branching.

**Why `_is_path` fallback:** New workflows may have fields not in any schema. Heuristic (null or contains "/") catches them.

# Nested genome injection (CoCulture)

CoCulture has `genome.GRCm39.fasta` and `genome.GRCh38.fasta` (nested). The injection logic:

```python
nested_orgs = [k for k, v in genome_cfg.items()
               if isinstance(v, dict) and re.match(r'^[A-Za-z]+[0-9]+$', k)]

if nested_orgs:
    # Inject ONLY for fields that exist in the config
    for org in nested_orgs:
        org_cfg = genome_cfg.get(org, {})
        for field in org_cfg.keys():
            base_key = f"genome.{field}"
            if base_key in base_paths:
                wf_extra[f"genome.{org}.{field}"] = base_paths[base_key]
else:
    # Flat injection
    for k, v in base_paths.items():
        wf_extra[k] = v
```

# Test resources

Located at `assests/test/`:

```
assests/test/
  data/
    ref/           # Touch placeholder reference files
    index/         # hisat2/, star/, bowtie2/, bwa-mem2/ index files
    smallrna/      # smallRNA BED, FASTA
    fastq/         # Touch placeholder FASTQ files
  meta_<Workflow>.tsv  # per-workflow meta files
```

# Summary output format

```
============================================================
[TEST] Results (11 workflows)
============================================================
  [PASS] PeakCalling
  [PASS] ncRNAseq
  [FAIL] CLIP
         ImportError: No module named 'common'

  Passed: 3, Failed: 8, Total: 11
  Failed workflows: CLIP, CoCulture, ...
```

# Pitfalls

1. SE samples in meta: fastq_2 MUST be a non-existent placeholder path (not empty/NaN)
2. conda-prefix must be local (not /data/...) to avoid PermissionError
3. Snakemake 9.x required for conda: + run: compatibility
4. Test summary must show ALL results, not crash on first failure
5. Test output goes OUTSIDE the repo (user requirement, absolute): a fresh system
   temp dir (`tempfile.mkdtemp(prefix="omics_test_")`, path printed as `Output:`)
   or `<--output-dir>/test` when explicitly given. NEVER `{cwd}/test` — the repo
   tree must stay untouched, and the old behavior's rmtree-on-start deleted
   tracked sources under test/. Do not put unit tests in the repo's test/ dir
   either (test_process_util.py was removed for this reason).
6. Schema is NOT the only source of truth — fallback to `_is_path()` heuristic for new fields
7. Nested genome detection uses `re.match(r'^[A-Za-z]+[0-9]+$', k)` (matches GRCm39, GRCh38)
8. Inject ALL path fields recursively (genome.*, Params.*, Procedure.*), not just genome.*
9. Baseline pre-existing failures BEFORE editing: CoCulture and DR fail schema
   validation on the test config (`Params.workflow.single_samples` empty) — use
   `--no-schema-validate` to get past it; DR then fails with
   `MissingInputException in rule DR_teffect_analyze` on `T*.call.cns` (test-data
   gap). Compare error signatures pre/post edits instead of expecting PASS.
10. **Run tests with `env -u PYTHONPATH python run.py ...`** — the Hermes runtime
    exports its own venv site-packages in PYTHONPATH; the smk env's python then
    imports Hermes's python3.x `pydantic_core` and snakemake dies on
    `ModuleNotFoundError: No module named 'pydantic_core._pydantic_core'` before
    parsing any workflow. This looks like a workflow failure but is pure env
    pollution.
11. **`--test shell` passes `--forceall` internally, which defeats seeded
    fixtures.** Snakemake deletes existing outputs of forced jobs before
    running them, so fixture CONTENT planted in an output file (units
    table, alias map, chain table) is wiped mid-run and input functions
    read empty files — failures look like product bugs but are harness
    mechanics. To test content-dependent paths, run snakemake directly:
    `OMICS_SCRIPT_ONLY=1 --rerun-triggers=mtime`, NO `--forceall`, seed
    content files in dependency order (upstream older) so checkpoints see
    fresh outputs and skip. Pre-create missing inputs (the harness's
    auto-placeholder loop is bypassed — iterate on MissingInputException
    `affected files:` and create them under test roots).
12. **`--target` accepts exactly one value** and `--rerun-triggers` is
    `nargs='+'` — loop targets in a script; use `--rerun-triggers=mtime`
    (`=` form) before positional targets or the target is eaten as a
    trigger choice.
13. **An empty-tree dry-run showing only checkpoint sentinels + `done`/`result`
    is correct, not a wiring bug.** Targets input functions stop at their
    first `checkpoints.get()`; dry-run never executes checkpoints, so the DAG
    can only list the sentinel checkpoint rules needed to resolve them.
    Real runs expand the full job surface right after "Updating checkpoint
    dependencies" (verified: a 6-job dry-run became 162 jobs). Judge
    input/output wiring from a dry-run taken with the module's index outputs
    already on disk, or from the real run's job stats — never "fix" the
    targets design based on an empty-tree dry-run.
14. **Wipe the module run sandbox (`<ROOT>/<group>/<module>_run/`) before
    a clean gate run.** Leftover fake fixtures (a seeded units.txt) make
    the next `--test dag` expand fake units and die with
    MissingInputException — a green-then-red flip with no code change.
    Placeholders registered before you overwrote them are still deleted
    at run end (the manifest tracks paths, not content).
