# Snakemake quick-reference pitfalls (verified this session)

Companion to `snakemake-module-wiring.md`; these are parse/build-time
behaviors verified empirically, in one place.

- Conditional rule outputs disable via EMPTY LIST (`[]`), never an empty
  string — `""` passes parse but dies at job build with "Empty file path
  encountered... use an empty list instead of the empty string". Applies to
  any mode-gated rule pair sharing a deliverable path.
- Required single-file inputs may return a BARE STRING from the input
  function; consume with `str(input.x)` directly. Optional inputs: prefer
  adding them to the input-function dict ONLY when configured and reading
  back with `getattr(input, name, "")`; the `[x] if x else []` list form
  (absence -> `[]`, falsy gate) is the accepted alternative. Wrapping
  required inputs in single-element lists and indexing `[0]` downstream is
  noise the user will call out.
- Every file a rule CONSUMES must be declared in `input:` (one input
  function + `unpack()`): Snakemake checks input existence at DAG build,
  so a missing file fails before any job runs. Paths read from config
  inside `run:`/`params` pass dry-run and fail mid-job on non-code causes.
- `run:` blocks may reference only input/params/wildcards/output/log — no
  module-level globals; normalize each config block once in a small
  function shared by the input function and `params:`. Missing required
  config: ValueError in the input function (DAG build), never silent
  defaults for scientific params.
- CNVkit `batch` (v0.9.14, read from the installed source):
  - writes ALL artifacts FLAT into `--output-dir` — a per-sample deliverable
    layout needs a staging dir plus a receipt-script relocation using BOTH
    globs: `<sid>.*` (tables: .cnr/.cns/.call.cnn/coverage) AND `<sid>-*`
    (plots: `-scatter.png`, `-diagram.pdf`) — miss the second and the plots
    are deleted together with the staging dir;
  - pools every `--normal` file into ONE shared reference — paired mode
    (each tumor against its OWN matched normal) must be one invocation per
    pair (a per-sample wildcard rule), never one command with multiple `-n`;
  - `-r/--reference` and `-n/--normal` are mutually exclusive (checked
    before any work); bare `-n` with no file builds a FLAT reference;
  - same file may appear in both tumor and normal sets (self-reference is
    allowed); sample IDs must be unique.
- "Does tool X support Y": read the tool's own `--help` and installed
  package source INSIDE the SIF
  (`/opt/conda/envs/<env>/lib/python3.x/site-packages/`) — e.g. Mutect2's
  `--germline-resource` (population AF, FilterMutectCalls stage) vs
  `--pon` (self-built panel, near-hard filter) semantics come from
  `_cmd_batch`/`call.py` docstrings, not from memory.
