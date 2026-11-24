# Snakemake Module Authoring and Wiring (Omics repo)

The repo's `modules/modules.md` and `subworkflow/subworkflow.md` hold the
conventions (rule template, naming, config dict fields, env naming). This
file holds the workflow ORDER, the wiring principles, and the verification
recipe those docs don't cover. Follow both.

## Workflow order

1. **Bin scripts first**, standalone against synthetic fixtures (see
   `templates/script_skeleton.py` for CLI/logging shape). They must pass
   `--help`, `--dry-run`, and one real run before any rule wraps them.
2. **Module**: `<tool>.smk` + `<tool>.json` + `<tool>.schema.json` +
   `<tool>.yaml` + `<tool>.def`/`<tool>.dockerfile` (the container recipes
   modules.md omits but most shipped modules carry) + `bin/` + a module
   `README.md` (start from `templates/module_skeleton.smk`). One module per tool or atomic
   analysis step (modules.md): combine only the
   upstream/downstream steps of ONE analysis; split whenever the module holds
   two different executable tools or can't be reused standalone — a shared
   conda env is not a justification for bundling independent analyses.
3. **Subworkflow wiring**: build the `*_config` dict (always include
   `ROOT_DIR` and `env`), `module X: snakefile: ... config: ...`, then
   `use rule <r> from X as <Workflow>_<r>` for every rule the workflow can
   trigger. Need the same snakefile twice on different inputs (e.g. on
   phased BAMs vs aligned BAMs)? Load it as a second module handle with its
   own config (`module foo_hap: snakefile: <same> ...`), don't parameterize
   one instance with wildcards. The same second-handle trick adds a paired
   (tumor/normal) variant of a single-sample module — `module manta`
   (germline, `variation/germline_sv`) + `module manta_somatic`
   (`variation/somatic_sv`, `logdir/group`), the paired rules living in the
   ONE .smk beside the germline rules; each instance's un-imported rules
   are inert (a clean dry-run is the proof). Paired rules use
   `{normal_sample_id}`/`{experimental_sample_id}` wildcards (the
   gatk_somatic convention) that bind from the concrete per-pair output
   paths node.py registers — the RULES need no `design_pairs`/expand config
   (only a `<module>_result` list-comprehension aggregate needs the pair
   list). Give the paired rule the germline rule's `rule_res()` key
   (`rule_res("manta_run")` inside `manta_run_somatic`) so it inherits the
   real mem/threads entry instead of falling to `resources.default` (a
   fresh per-rule key with only a `default` block present under-allocates).
   In node.py, mirror the existing somatic-SNV pair judgment for the
   somatic-SV path: register the per-pair somatic output and skip germline
   for the paired samples using the SAME sample list the SNV path already
   collected — one pair judgment, not two.
4. **node.py `run<Workflow>`**: register every output file the workflow
   should produce. This registration IS the flow control — module .smk files
   define all rules unconditionally and gate nothing; per-analysis
   `enabled` flags in the config decide which outputs get registered.
   Cross-sample outputs (matrices, contrasts) register after the per-sample
   loop; parse user tables (e.g. design TSV) here to enumerate wildcards
   like contrast names.
5. **Config**: a new rule or param gate lands on THREE surfaces in the
   SAME change — the workflow's `config/<W>.json` + `<W>.schema.json`, AND
   the module's own `<tool>.json` (defaults doc) + `<tool>.schema.json`
   (the repo's flat schema format, not JSON Schema); stopping at the
   workflow config leaves the module self-description stale and the change
   comes back unfinished. Gate with `SchemaValidator`: `sv =
   SchemaValidator(); sv.load('<schema>'); errs = sv.validate(json.load(...))`
   — empty error list on the module pair is the pass. If the WORKFLOW schema
   reports errors, re-validate the HEAD version of the config first: some
   required fields (e.g. scRNAseq `Params.scanpy.tissue_samples`) are filled
   only at runtime by `run<Workflow>()`, so the error can be pre-existing
   rather than yours. Add required external files as null placeholders plus
   a fill-in checklist doc (see SKILL.md step 6).
   A COMPOSED workflow (one replicating two parent workflows' analyses,
   e.g. DNA chain + RNA chain + joint module) inherits BOTH parents'
   surfaces in the same change: the UNION of their meta columns (plus its
   own routing column) and the UNION of their Params sections in workflow
   config + schema — a parent param block left out silently downgrades
   that chain to template defaults. Where two chains' modules read the
   SAME Params key with different modes (report title/genome, sexcheck
   DNA-vs-RNA `data_type`), ONE shared section collides: give each chain
   its own section (`Params.RNAseq_report`, `Params.sexcheck_RNAseq`) and
   map it to the module's fixed read key inside that module's `config`
   dict in the subworkflow.
6. **Verify**: CLI smoke harness + wiring dry-run (below).

## Wiring verification recipe

Build a scratch project (fake input files are fine — the DAG only checks
existence), then generate the real `raw.json` by calling the registration
function, which also tests node.py itself:

```python
sys.path.insert(0, "/data/16T/luosg/workflow/Omics")
from src.common.util.type import SampleInfo
from node import run<Workflow>
raw_json = run<Workflow>(datajson, {"s1": SampleInfo(sample_id="s1")},
                         indir, outdir, [])
# assert expected outputs (contrasts, per-hap, ...) are registered
```

   Harness pitfalls: `SampleInfo` must carry the RESOLVED organism
   (`resolve_genome(organism)`, which MetaUtil applies at parse time) — a
   raw spelling like `mouse` keys `genome_paired_samples` differently from
   `genome.references.<GRCm39>` and per-genome input functions die at DAG
   build with `GTF file for genome mouse not found`. In a persistent
   Python session `import node` caches the OLD module: `importlib.reload`
   before re-testing an edited `run<Workflow>`, or the harness passes
   against stale code while the real run fails.

Then require a clean DAG build (no `--use-conda`/`--sdm` needed for `-n`):

```bash
snakemake -s workflow/Omics/subworkflow/<W>.smk \
    --configfile <outdir>/raw.json --cores 1 -n
```

Running through `run.py` instead (real meta): put the smk env's bin on
PATH first (`export PATH=$HOME/miniforge3/envs/smk/bin:$PATH`) — run.py
shells out to bare `snakemake` and dies with `Command not found` AFTER
raw.json is already written; it also demands `--sdm` (or
`--conda-prefix`) even for `--dry-run`. scRNAseq dry-run probes also need
placeholder LLM_* env vars or the DAG truncates at scanpy_merge — probe
gotcha in `references/scrnaseq-automode-qc.md`.

`run.py --test <wf>` is the one-command smoke: it resolves
`assests/test/meta_<wf>.tsv`, falling back to numbered variants
(`meta_<wf>_1.tsv`, …) — first variant by default, the log states how to
pick another (`--test <wf>:<variant-file>`) — and injects test reference
paths plus test-mode defaults for scRNAseq's required top-level axes
(`counters`, `aligner`). Needs the smk env's snakemake on PATH. PASS/FAIL
is judged on the DAG dry-run, so it is the cheapest end-to-end wiring
check before any real-data run. The INVERSE of the config-gate rule also
holds: modes derived from meta design pairs (a paired-design key filled
from `build_design_pairs()`) ARE exercised by the default test — the
test meta carries designPairs, so `run<Workflow>()` flips the derived
mode ON and the dry-run instantiates its wildcard jobs. That is the gate
that catches registration drift in such modes (all-samples outfiles
registered while the mode only produces per-pair tumors — the mode's
input function raises on the unpaired samples).

Read the job table: every rule you wired should appear with the expected
per-sample counts. A parse error here means a `use rule` name or a parse-time
expression is wrong; a MissingInputException names the fake input to add.

A direct-call harness exercises node.py but NOT run.py's dispatch: when a
`run<Workflow>` signature changes, patch its `WORKFLOW_DISPATCH` lambda in
run.py in the SAME change and make one verification pass through run.py
(real meta or `--test`) — a lambda still passing the old argument (`sp`
where the parameter became `group_pairs`) passes every direct-call check
and dies only on the user's real run.

## Per-rule resources (config["resources"])

Workflows carry a top-level `resources` block consumed by `rule_res(name)`
from `modules/common/common.smk` — merge order `resources.default` <
`resources[name]`, missing keys fall back to `default`, and the lookup key
is the RULE NAME. Wiring it into a workflow touches BOTH ends; doing only
one changes nothing:

1. **Config template** (`config/<W>.json`): a top-level `"resources"`
   object with `"default"` plus one `{"threads": N, "mem_mb": M}` entry
   per rule.
2. **Module rules**: `threads: rule_res("<key>").get("threads", N)` plus
   `resources: mem_mb=rule_res("<key>").get("mem_mb", M)`, the literal
   fallback equal to the configured value. When the rule feeds threads
   into the tool's own flag (`params.nthreads`, cellranger
   `--localcores`), source that param from `rule_res()` too — otherwise
   the scheduler accounts a different job than the tool actually runs.
3. **Subworkflow pass-through**: every `*_config` dict built in the
   subworkflow .smk gets `"resources": config.get("resources", {})` — in
   EVERY branch (input_mode/aligner switches mean several near-duplicate
   config dicts per module). A missed dict leaves `rule_res()` an empty
   map and that branch's rules silently fall back to defaults.
4. **Schema sync** (`config/<W>.schema.json`): one entry per resources
   key, `{type: dict, required: false, properties: {threads: int,
   mem_mb: int}}` (the per-key style RNAseq uses). Without it the config
   still runs, but `SchemaValidator` skips the block: dot-notation
   overrides (`--resources.<rule>.mem_mb N`) lose type casting and typos
   in a key pass silently. After editing any config template, validate
   the template with `SchemaValidator.validate(cfg)`; when it reports
   errors, re-run against the HEAD version of the file first — some
   required fields (e.g. scRNAseq `Params.scanpy.tissue_samples`) are
   filled only at runtime by `run<Workflow>()`, so the error can be
   pre-existing rather than yours.

Cheap drift check: extract the `rule_res("...")` keys from the module .smk
files and diff against the config block minus `"default"` — the sets must
match exactly.

Determining values: ground them in what actually ran, not guesses — the
threads actually used (read the generated wrapper .sh under the run's
outdir, e.g. cellranger's `--localcores`), per-sample output sizes, wall
time from the rule logs' Start/completed timestamps, and the host budget
run.py auto-detects (~94% of total RAM, passed to snakemake as
`--resources mem_mb=…`). Headroom goes to the heaviest rules (in scRNAseq
that is the scanpy merge/auto step: multi-GB h5ad per tissue, hours of
runtime).

Verification shortcut: a full clean DAG is not needed to prove the field
lands — `snakemake -n` prints a `resources: mem_mb=…` line per job; grep
those lines and compare against the config. Display caveat: `threads:` is
capped by `--cores N` (a rule configured for 16 shows 8 under
`--cores 8`); the mem_mb value is printed unmutated. Prove the whole
schema+plumbing chain in one command: one `run.py --test` dry-run with a
dot-notation override (`--resources.<rule>.mem_mb 32000`) and grep the
job block for the overridden value — that exercises template → raw.json →
schema typing → subworkflow `resources` pass-through → `rule_res` in one
shot.

### Retrofitting existing rules to rule_res (batch conversion)

The `.get("x", N)` code fallback is consulted ONLY when neither
`resources.default` nor `resources[key]` carries the key — with a
`default` block present, every entry-less key inherits `default` ENTIRELY.
So converting a literal `threads: N` (or adding a first
`resources: mem_mb=...`) without seeding `resources[key]` silently moves
the rule to the default values. Retrofit discipline:

1. Seed the entry from the rule's own number in the SAME change (threads =
   old literal, mem_mb = the tier the tool class warrants). For keys whose
   variants disagree, one shared entry wins over per-variant fidelity:
   values come from the NORMAL variant (see the standing rule in SKILL.md).
   Workflows whose templates carry NO `resources` block need no entries —
   there the code fallbacks ARE the values.
2. Behavior-preservation gate: capture `snakemake -n` job tables BEFORE and
   AFTER the batch (parse each `rule <name>:` block's `threads:` and
   `resources:` lines keyed by (rule, wildcards)); the job set must be
   identical and every threads value unchanged — only mem labels may grow.
   A threads diff means an entry/fallback mismatch, not an intended change.
   Then `run_module.py --test all` (parse gate over every touched file).
3. Config entries must land in the TEMPLATE (`config/<W>.json`) —
   run.py regenerates raw.json from it on the next launch; for a rerun
   that replays raw.json directly, patch the materialized copy too.
4. Keep `threads:` declaration shapes consistent per rule family: a
   literal, a multi-line literal, and a `rule_res` line for the same rule
   invite divergent fallbacks — normalize to the `rule_res` single-line form
   when converting.

## Config provenance and reference registration

- `run.py` loads `config/<Workflow>.json` as the template on EVERY
  invocation, and `run<Workflow>()` rewrites `<outdir>/raw.json` from it.
  Hand-edits to raw.json are clobbered on the next run: register persistent
  values (reference paths, defaults) in `config/<W>.json`; make per-run
  changes as run.py dot-notation CLI overrides
  (`--genome.default X`, `--genome.references.<name>.gtf /path`,
  `--Params.<mod>.enabled false`), injected into the nested
  config before raw.json is written.
- The clobber runs BOTH directions: `run<Workflow>()`/node.py POST-PROCESSES
  the template while writing raw.json and may unconditionally ASSIGN over a
  config value (e.g. `Params.function.<genome>.gsea.gmt` and `.gsva.gmt` are
  hardcoded to the GSI genesets in the RNAseq registration loop). When a
  config edit "does not take effect" (generated wrapper .sh / raw.json still
  shows the old value), diff that key in raw.json against the template FIRST,
  then grep node.py for an assignment to the same key. Fix at the assignment:
  it may fill a missing value but must let an explicit config value win —
  editing the template alone can never work while a hardcode overwrites it.
  Explicit-wins governs USER knobs; a flow-facing derived field (a species
  vocabulary resolved from genome.default) is instead REWRITTEN at
  generation with its customization point in node.py. Decide which a field
  is before "fixing" either pattern.
- `node.py._replace_server_paths` migrates ONLY string values that start
  with a FOREIGN entry of `SERVER_DATABASE_DIR` (the per-server `Database`
  roots). Paths outside those roots (repo `assests/`, home dirs, other
  mounts) pass through untouched — a config value copied from another
  machine's layout stays invalid and fails only when the consuming rule's
  input function runs its `_require`/`os.path.exists` check. Correct such a
  value at the config entry; the migrator will never fix it. The prefix
  match has no trailing-slash boundary (`/srv/Database2/...` matches
  `/srv/Database`), so treat it as a DB-root rewrite only.
- Config layout convention: per-analysis gates are FLAT
  (`Params.<mod>.enabled`, no `downstream` nesting), run paths live under
  `Params.workflow.{indir,outdir,logdir,samples,raw_files}`, and
  `group_pairs` lives under `Params.function` (top-level
  `indir/outdir/logdir/samples/raw_files/group_pairs` is the legacy
  layout). `node.py._init_raw_json` keeps a workflow-name whitelist for the
  new layout: a workflow reads `Params.workflow.*` only after its name is in
  that whitelist AND `run<Workflow>()` writes samples/raw_files there.
  Change reader and writer in the SAME change — a half-migrated pair makes
  every module parse its `config.get(...)` defaults (`outdir="output"`,
  empty samples) and the whole DAG fails while the config looks fine.
- The genome block is nested (`genome.default` + `genome.references.<name>`)
  but modules read FLAT keys (`config["genome"]["gtf"]`). Resolve the
  default reference at subworkflow level and project the needed keys into
  each module's config dict (one key list per module); never make a module
  walk the nested structure.
- Filling a genome entry: grep the enabled modules for `_require(` to get
  the full required-key list before the run — `fai` is needed beyond tracks
  whenever a rule needs chrom sizes (e.g. an FDR peak caller's shuffled
  null); generate it locally with `samtools faidx` instead of leaving it
  null. GCA-level NCBI assemblies can ship NO annotation (zero gene
  zero gene features): check the assembly's `*_feature_count.txt` and FTP
  listing before promising a GTF can be fetched, and prefer liftover of the
  same-strain annotation or disabling the annotation-dependent modules
  (projection recipe: `references/annotation-projection.md`).

## Config JSON shape conventions (user-mandated)

Full spec lives in the repo docs (`subworkflow/subworkflow.md` 「JSON 规范」,
`modules/modules.md` 脚本撰写规范 #9) — these are the binding rules:

- **Templates record the COMPLETE run state.** Every live key stays in the
  template, INCLUDING override keys node.py auto-fills at runtime — the
  placeholder value (`[]`/`null`) itself encodes "not overridden this
  run", so audit/repro of a run never requires reading node.py. The
  deletion test is READERSHIP (zero consumers across module tree +
  node.py + run.py), never "it gets auto-filled" — and keys with zero
  readers are still deleted in the same change.
- **Mutually exclusive routes become discriminant objects**, genome-shaped
  `{default, options}` (the region_axis pattern): option-block names ≡ the
  enum values; the parser asserts `default in options` at DAG-build time
  and rejects flat strings; route-specific keys live INSIDE their option
  block (ownership test: "does this key still mean anything on the other
  route?"); unselected options stay visible-but-unread (complete state).
  Cross-module route semantics (a route deciding a GENERIC module's
  behavior, e.g. TE axis → sigtest feature column) are translated in
  node.py — generic modules never grow workflow-specific route blocks.
- **One knob, one switch.** A plot `formats` list (`[]` = no figure)
  absorbs on/off booleans like `no_plot` — two switches for one knob can
  contradict and always drift apart.
- **No compatibility branches for config shapes.** run.py regenerates
  raw.json from the template on every launch, so the template IS the
  contract. When a shape changes, land template + module json + both
  schemas in ONE change, and migrate any LIVE raw.json in place (each job
  subprocess re-reads it from disk mid-run) instead of keeping a legacy
  parse branch.

## Cross-module wiring (chained modules)

When one module consumes another module's outputs, the consumer's config
gets the producer's location by REFERENCE, never by a hand-written copy of
the same path:

- **Module self-containment (user-mandated):** a module's rules invoke
  ONLY scripts under its OWN `bin/` — never another module's script via
  `ROOT_DIR`. When the intended data flow is "producer prepares input
  files → generic tool consumes → postprocess" (long table →
  significance test → significant-objects BED), wire it as a ping-pong
  chain: the producer module keeps BOTH the prepare rule and the
  postprocess rules (its `*_split`/`*_top_loci` rules take the tool's
  outputs as `input:` through a `<tool>_dir` config key), the tool module
  stays generic (input table as its own config key, zero knowledge of the
  producer), and the subworkflow joins them with `use rule` on both
  modules. The cross-module contract is FILES only — that is what lets a
  module directory copy/migrate standalone; one cross-module script
  import breaks the moment the directory moves. When the rule is not yet
  in modules.md, add it there in the same change.
- Prefer `"<input>_dir": <producer>_config["outdir"]` (e.g.
  `"motif_dir": fiberseq_motif_config["outdir"]`, `"vcf_dir":
  deepvariant_config["outdir"]`). A physical path must appear exactly ONCE
  in the subworkflow; two f-string copies of the same directory drift apart
  on the first rename.
- Snakefiles execute SEQUENTIALLY at parse time: a config dict referencing
  a dict defined LATER in the file raises NameError when the workflow loads
  (dry-run catches it instantly). This bites scripted INSERTION too: a block
  appended after an anchor rule is placed BEFORE other dicts it references
  (`bamCoverage_config` defined further down) — when inserting a consumer
  block via anchor replace, grep the file for every name the block reads and
  insert after the LAST definition, not after the producer's `use rule`.
  When the producer is defined after the consumer (e.g. a phased-BAM dir
  consumed by an early analysis rule), hoist the path to a module-level
  constant (`phased_dir = f"{outdir}/common/5_phased_bam"`)
  defined before both and have the producing config use the same constant.
  A dry-run NameError naming a config dict is ALWAYS a forward reference of
  this kind — hoist, do not reorder the module blocks. Same law inside
  node.py: a registration block referencing a path constant must sit
  after that constant's definition.
- Inside the module .smk, such inputs arrive as their own config keys
  (`motif_dir`/`quant_dir`/`annot_dir`/`hap_dir`) with fallback
  `config.get("xxx") or indir` — never derive them from `indir`.

## Runtime unit discovery (checkpoint fan-out)

A module whose per-unit jobs enumerate an output tree PRODUCED BY THE SAME
DAG cannot use parse-time `glob_wildcards` — the tree exists only after the
producer runs. Pattern (the function/pseudobulk_go shape):

1. A `checkpoint function_<x>_index` with the producer's key per-group
   artifact(s) as `input:` (e.g. per-group report htmls — the same gate
   node.py uses to register the producer) so the scan runs after the
   producer, writing a `units.txt` of `<a>/<b>/...` unit paths.
2. A `<module>_result` rule whose `input:` is a FUNCTION reading that
   checkpoint output (`checkpoints.<name>.get(**wildcards).output.units`),
   expanding one target per unit — snakemake re-evaluates after the
   checkpoint and builds the fan-out.
3. node.py registers ONE fixed sentinel (`.../enrichment.done`, written by
   the result rule) under the config gate — the sentinel pulls the
   checkpoint and the whole fan-out without node.py enumerating units.

Pitfalls: the scan function must apply the same exclusions as the
parse-time glob (aggregate tables one level up, tissue-dir agreement — see
the data-driven discovery bullet in SKILL.md) and the first real run must
assert the discovered unit count against an independent count of per-unit
files; an empty `prerequisites` list is legal for standalone runs (the
ordering edge exists only in same-DAG wiring); only `checkpoints.X.get()`
sequences on a checkpoint — pointing `input:` at the scanned files directly
races the scan and reads a half-populated tree.

## Wiring gotchas

- A staging-link helper (`MetaUtil._link_file` shape: realpath src, makedirs,
  skip/replace the dst link) must validate EXISTENCE, not path-string
  equality: `os.path.realpath` resolves a dangling link to its target string
  regardless, so `realpath(dst) == src` happily skips when BOTH sides point
  at a path that no longer exists — and `os.symlink` creates a dangling link
  for a missing src without error. Fail fast instead: raise FileNotFoundError
  naming src and dst when `os.path.exists(src)` is false (the error surfaces
  at meta-preparation with the offending meta path, instead of as Snakemake's
  cryptic `Unable to obtain modification time ... although it existed before`
  mid-DAG), and treat a dangling dst as replaceable, logging the swap.
  A rule's skip-branch that passes ITS input through as output must link the
  staging-layer input path — resolving through with `$(realpath ...)` pins
  the rule output to external raw-data paths that dangle wholesale when the
  data dir is renamed (see snakemake-run-triage's dangling-symlink section
  for the DAG-deadlock triage).
- Registered outfiles must match rule `output:` paths character-for-character,
  or Snakemake silently skips or rebuilds everything. The same law binds
  the ENGINE's write paths to the rule's declared outputs: a rule gated
  `enabled: false` since it shipped can carry a latent path mismatch
  (engine writes `<outdir>/<contrast>.tsv` flat, rule + downstream
  consumers declare `<outdir>/TEcount/<contrast>.tsv`) that no dry-run
  ever caught — dry-runs never execute the script. The first gated
  production run surfaces it as MissingInput on `rule all`. When newly
  enabling a long-dormant rule, run the ENGINE once on a small fixture
  and assert every declared output lands, and grep node.py's
  registration for the same path.
- When a past pipeline run and the CURRENT rule source disagree about what
  ran (rule file edited after the outputs landed), adjudicate with the
  EMBEDDED records, never the .smk or the wrapper .sh copies: the
  `##GATKCommandLine=` lines inside the final VCFs, cmd-receipt timestamps
  vs output mtimes, and git log of the rule file. The plain `*.sh` beside
  each output is OVERWRITTEN by every rerun and only reflects the LAST run;
  a log/cmd receipt that disagrees with the VCF header means the wrapper
  was overwritten by a later (possibly reverted) attempt. If the user says
  an executed run was wrong and names the fixed design (e.g. strain
  resource feeds Mutect2 at CALL time; FilterMutectCalls re-reads the
  prior from the raw VCF header and takes no --germline-resource), write
  downstream text to the FIXED design, not to what the stale artifacts
  record — and label which numbers came from which run until the rerun
  lands.
- Verify every number before it enters a manuscript: recompute counts from
  the artifact itself with bcftools/awk (PASS records, germline-flagged
  records, per-channel spectrum counts), never trust the narrative layer
  (module summaries, cached TSVs) when the raw VCFs are on disk. Strain
  counts / record totals in a methods sentence come from the source VCF
  itself (`bcftools view -s <strain> | grep -vc '^#'`; the #CHROM sample
  columns), not vendor archive pages — an archive page understates the
  release it describes (36 strains on the page vs 52 in the rel2021 VCF,
  with MGP52 in the filename encoding it all along).
- Probe tool flags inside the ACTUAL SIF before wiring them — the
  GATK-packaged Picard tools lag standalone Picard, and a flag that is
  documented upstream (`--THREADS` on CollectHsMetrics) dies at job start
  with `THREADS is not a recognized option` under GATK 4.6.x. Run
  `apptainer exec --bind /data/16T <sif> gatk <Tool> --help | grep -iE "thread|parallel"`
  first (the bind matters for any probe that touches data files; --help
  alone runs without it); when the help shows no threading option the tool is
  single-threaded (~10–20 min per 40M-pair BAM for CollectHsMetrics), so
  the resources `threads` entry is scheduler accounting only and speedup
  comes from per-sample job concurrency, not the flag. Picard interval
  tools (CollectHsMetrics BAIT/TARGET_INTERVALS) need an
  `.interval_list`, not a BED — convert with BedToIntervalList
  (--SEQUENCE_DICTIONARY from the genome dict) and, for a coverage-derived
  targets BED, set bait = target (there is no separate bait design).
- A snakemake run killed mid-job (foreground timeout SIGTERM, session
  cutoff) leaves `.snakemake/incomplete` markers: the next launch reports
  `Incomplete files: ...` and refuses to rebuild them — rerun with
  `--rerun-incomplete`, not `--force`. Any per-sample tool run that can
  exceed the ~10-min foreground cap must be launched as a background job
  (`background=true`, then poll the output file + rule log) instead of a
  foreground call you will have to kill.
- A rule that produces QC metrics (metrics tables, per-sample stats) is
  integrated only when qc_summary consumes it TOO: parser function +
  `PARSERS` entry, `qc_dirs` referencing the producer config's `outdir`,
  a `qc_anchors` template (CONDITIONALLY injected when the producer is
  assay/config-gated — an anchor for files a WGS run never produces fails
  the DAG), registration in `modules/qc_summary/metrics.md`, and
  `core_order`/`--plot` choices. The binding checklist is `modules.md`
  「QC 指标接入规范」; node.py gates the outfiles registration per assay
  so inapplicable samples read NA by design.
- End-to-end test a NEW parser against the real run tree, not synthetic
  fixtures only: run `qc_summary.py` directly with `--qc-dir
  <stage>=<real output dir> --sample <ids from a COMPLETED run>` into a
  scratch outdir and read the log lines `stage '<name>': <sample>=N
  metrics` — one sample showing the full whitelist count and the rest
  0 (files not yet produced) is the expected pre-run state and proves NA
  degradation instead of a crash. A python interpreter carrying the
  module's deps (pandas/matplotlib) may differ from the system python —
  probe `for p in ~/miniforge3/envs/*/bin/python; do $p -c 'import
  matplotlib, pandas' && echo $p; done` and put that env's bin on PATH
  for the probe; under the SIF the rule itself resolves its own deps.
- A mechanical convention rollout across the whole `modules/` tree (e.g.
  dual-write receipts) is a scripted-transform job, not N hand edits: probe
  2-3 files to enumerate the receipt-definition STYLES first
  (`os.path.join(sample_outdir, f"..._{current_time}.sh")`, bare f-strings,
  inline `time.strftime`, single-line semicolon bodies, multi-line joins),
  write one transformer with a per-anchor occurrence-count assert for the
  dominant style, and hand-patch only the minority styles it cannot match.
  Gate the result with a repo-wide grep that zero unmatched patterns remain,
  then `snakemake -s <file> --list-rules` over EVERY touched file (parse
  check), then one live small-fixture run proving the receipt pair lands.
  Watch generated filename f-strings: dropping the `f` prefix under scripted
  replacement emits a LITERAL `{wildcards.x}` filename that only a real
  execution catches.
- Cross-sample outputs derived from meta design/group pairs silently vanish
  when the meta's prepare path drops the design column: every
  `MetadataUtils.prepare_*_meta` branch must parse design/group (the shared
  `_parse_design`) — new meta shapes (bam, ms) tend to skip it, so
  `build_design_pairs` returns zero pairs and those DAG leaves quietly
  disappear while the meta itself looks fine. Smoke the REAL meta through
  `MetadataUtils.run()` and check `info.design` plus the pairs lists before
  trusting a dry-run that should contain cross-sample rules.
- MissingInputException/MissingRuleException naming final outputs whose
  rules DO appear in `--list-rules` is a config-layout mismatch, not missing
  rules: module globals resolved to their defaults. Tell-tales in the parse
  log: paths built from defaults (`output/...`) or a double slash from an
  empty wildcard. Diff the keys the subworkflow READS against the keys
  node.py WRITES before touching rule code.
- Optional reference files belong in input FUNCTIONS, never bare `input:`
  expressions (parse-time evaluation; see SKILL.md pitfalls).
- A standalone `snakemake -s modules/<tool>/<tool>.smk --configfile cfg.json`
  run gets none of the subworkflow config-dict conveniences: the JSON must
  carry `ROOT_DIR` (common.smk's `setup_logger` import bootstrap dies
  otherwise) and `env` (for `sif()` resolution), same as a `*_config` dict
  would. Targets named on the command line must be ABSOLUTE to match
  absolute rule outputs — a relative target raises MissingRuleException
  against rules that exist. Write any `nargs='+'` option in equals
  form — `--configfile=cfg.json`, `--rerun-triggers=mtime`: the space form
  swallows the next positional (your file target) as another value, and the
  the absorbed target later fails with a confusing FileNotFoundError naming
  the target path itself. The same trap bites flags with a fixed value
  list: `--sdm apptainer <target>` parses the target as an invalid
  `--sdm` choice — write `--sdm=apptainer`. Under mtime-only triggers a
  rule-body edit does NOT re-run existing outputs — `--forcerun <rule>`
  after changing the generated-script logic.
- A deliverable whose docstring/comments claim a downstream consumer
  ("regionplot-ready BED", "report-consumable TSV") is INTEGRATED only
  when a grep shows the consumer actually reads it — an output shaped FOR
  a tool but never wired into its config is aspirational, and the user
  will ask 「是否真的接入了X」 when the gap surfaces. Before claiming
  integration in a comment, grep the consumer module's .smk + the
  workflow's Params for the path/key; zero shared references means call
  it "compatible/candidate" in the docs, never "ready".
- Auto-wiring a produced shortlist BED into a per-region figure module
  (top_loci.bed → regionplot) has FOUR decision points to settle with the
  user BEFORE implementing (they will stop an in-flight implementation to
  discuss): (1) volume cap — every region renders a multi-track figure at
  seconds each, so a large significant set means hours; take top-N per
  contrast into the auto-wired BED, full set stays in the TSV; (2) track
  relevance — the workflow's track producers may not include the mod_type
  the significance ran on (cpg analysis vs m6a/accessibility tracks):
  add the missing density track or state the mismatch explicitly;
  (3) gate semantics — auto-fill regions only vs auto-enable the consumer
  too (auto-enable invites surprise compute on the next run; prefer
  filling regions and leaving `enabled` to the user); (4) aggregation —
  one merged BED across contrasts (dedupe by region name, panel name =
  BED col4) vs per-contrast regionplot runs (needs a new output-dir
  axis). Hand-filled config `regions` always wins over auto-wiring.
- Snakemake invokes input FUNCTIONS as `f(wildcards)`: declare the
  parameter even when the body ignores it — `def _table():` dies at DAG
  build with `TypeError: _table() takes 0 positional arguments but 1 was
  given`, pointing at the `input:` line.
- A skip/guard branch inside a rule (empty-BAM guard, "no aligned reads")
  must still produce EVERY declared output — node.py registers outputs
  unconditionally, so a partial-output `exit 0` guarantees MissingOutput
  on the next run. Emit header-only placeholder files for the missing
  outputs in the guard branch, and verify by replaying the generated
  receipt script with stubbed tools on PATH.
- Rules missing a `log:` directive are INVISIBLE to dry-run (the run
  block compiles with `log` unbound; `str(log)` dies only at job time)
  and to run_module --test. Gate before commit with a repo sweep: every
  rule whose body has run/shell/script must also have `log:`; plus grep
  run blocks for `str(log)` under rules lacking it. Symptom when missed:
  NameError at job start on an otherwise-green wiring. Caught once when
  a refactor dropped the line from a rule mid-session (fiberseq_mods
  longtable).
- Before adding ANY import to a module .smk, check common.smk's import
  block first (modules.md 导入去重): sys/os/time/shutil/tempfile/
  subprocess/shlex/re/logger ride in via include — re-importing them is
  noise that accumulated to 186 lines across 102 files before a sweep.
  Params go in params/use-sites, not module globals (modules.md Params
  不得无故提升); the only allowed module-level values are those the
  parse-time directives (input/output/log/threads) themselves need.
- Module namespaces are FULLY isolated from the subworkflow's — verified
  empirically (2026-11): a subworkflow-level `include: common.smk` does
  NOT propagate to rules pulled in via `module`/`use rule` (params-time
  name lookup and run-block function calls both NameError in mod.smk);
  a module must include common.smk ITSELF, and double-include (parent
  + module) is harmless. Reverse audit: every module .smk referencing
  setup_logger/rule_res/sif/RECEIPT_DIR/_require must carry its own
  common/common.smk include. A SUBWORKFLOW .smk with its own top-level rules needs `rule_res`/`sif`/`_require` too: include `../modules/common/common.smk` (modules.md 组装规范) and delete any local copy of the shared helper — one definition ever. But set `config.setdefault("OUTDIR_ROOT", config.get("outdir", "output"))` BEFORE that include: common.smk makedirs RECEIPT_DIR at include time and a top-level raw.json carries no OUTDIR_ROOT, so without the setdefault the receipt pool lands in a stray `output/log/cmd` under the workdir instead of the workflow's output dir (module configs get OUTDIR_ROOT passed explicitly; the top-level workflow is the only surface where it is missing). Corollary: a header-only
  per-sample BED is the guard's LEGITIMATE production footprint — a
  downstream cross-sample consumer (region-axis aggregation over all
  samples) must tolerate a sample contributing zero regions instead of
  crashing or silently dropping the whole run.
- A top-N filter feeding a downstream per-panel consumer (regionplot: one
  figure per region) must rank ONLY the rows that yield a downstream
  record: an unparseable feature id (gene symbol among region ids) that
  wins the sort by p silently eats a slot after the regex skip, and
  "top 20" delivers 19. Filter parseable rows BEFORE ranking; keep the
  FULL set in the auditable TSV, trim only the convenience BED, and
  expose the knob (top_n) through module json/schema + workflow config
  json/schema in the same change.
- Sample grouping for a group-level analysis must come from the META
  design (run<Workflow>'s group_pairs / samples_info_dict[...].group),
  never a hand-filled design file the workflow already knows: the user
  fills the meta once; requiring a second design_tsv for a NEW module
  (even "the same file diff uses") is redundant configuration the user
  will rightly reject — and when they do, remove the field ENTIRELY, do
  not keep it as an "override" escape hatch: a fallback chain
  (`own design_tsv or sibling.Params.diff.design_tsv or meta`) lets a
  filled sibling-module field silently WIN over the meta-derived groups,
  so two modules test different groupings with no error. Pattern: node.py
  derives {group: [samples]} + contrast names from group_pairs via ONE
  shared helper (e.g. `_contrasts_from_group_pairs`) consumed by every
  group-level branch (mods, diff, sv), and writes them into the module's
  Params block; engines take the group map as a JSON object arg
  (`--group-samples '{"g":["s1",...]}'`, the Params dict shape verbatim
  via `json.dumps` — NEVER a hand-rolled 'gA:s1+s2,gB:s3' string format,
  see module-house-rules.md). Missing meta raises naming
  the fix. Also: name the Params block after the module directory exactly
  (fiberseq_mods, like quant/diff/annotate) — invented short names
  ("mods") look like a different module to the user.
- Before explaining, migrating, or pruning a config block, AUDIT each
  key's consumption: grep the module tree (.smk + bin/), node.py, and
  run.py for reads of the key, and check each hit's surrounding config
  block — a same-name hit in node.py can belong to a DIFFERENT module
  sharing the key name, so the hit proves nothing until its block is
  verified. Keys with zero readers are dead weight from an earlier
  design, not hidden features: delete them from all four surfaces in the
  same change instead of documenting them. A fallback chain
  (groups_by_contrast -> groups -> derive) counts as a reader for every
  key in the chain — standalone module use is a legitimate consumer, so
  fallback keys stay. List dead keys BY NAME when reporting (the user
  cannot judge a claim without the list), and delete rather than
  explain — a config block whose every key has a consumer is the only
  shape the user can trust without re-auditing.
- modules.md 规则编写风格 bans hand-built command STRINGS inside
  f.write: EVERY command (guard printf, count/pipeline segments, cleanup
  rm) is a list assembled element-wise, joined only at write time —
  pipes are join separators between two list-joined segments (the
  bcftools_population idiom), and the awk program is ONE list element.
  Arguments with spaces/specials (awk program, printf formats) go through
  the `" ".join(shlex.quote(str(x)) for x in cmd)` form (要点 6), which
  also replaces the old hand-escaped quoting exactly. Byte-compare the
  regenerated receipt against the previous production `.sh` (line-set
  diff, normalizing tmp paths) to prove semantic equivalence.
  STRONGER form (user-mandated, now in modules.md 逻辑收敛到 bin/ 脚本):
  when a rule's receipt needs guard branches, `$(...)` substitution, or
  multi-stage orchestration (extract → null → call → clean), that is
  support logic mislocated in the .smk — move it to a self-contained
  engine script under the module's bin/ (phase functions + placeholder
  outputs on every exit path) and shrink the receipt to ONE
  `python bin/<engine>.py ...` list-built command. Reference impl:
  modules/fibertools/bin/call_peaks.py + ft_call_peaks rule.
- A `<module>_result` panel rule whose inputs carry a NON-sample wildcard
  (`{contrast}`) cannot list bare wildcard paths — an input-only rule has
  no outputs to bind wildcards from (`Wildcards in input files cannot be
  determined from output files`). Pass the axis in as a config list (the
  subworkflow derives it from its group_pairs) and `expand()` at parse
  time (the scanpy_result shape); an empty list is the legal off state.
  Corollary: `run_module.py --test` cannot prove this class of wiring —
  its accepted-stop classes (missing input, unbound wildcard,
  config-gated raise) fire first, so a PASS validates neither
  non-sample wildcard binding nor `sif()` env resolution; one standalone
  real run does (`--configfile=cfg.json --target-jobs
  <module>_result:<axis>=<value>`, with `env` mapped in the config).
- To really execute a module rule before its SIF exists, prepend a conda
  env that carries the bin script's deps onto PATH — the generated
  wrapper calls bare `python`, which otherwise resolves to the smk env's
  python and dies on ModuleNotFoundError.
- BARE `--forcerun <rule>` CANNOT force jobs of a WILDCARDED rule whose
  outputs already exist — the DAG is empty and snakemake prints "Nothing to
  be done (all requested files are present and up to date)". Only explicit
  `rule:wildcard=value` targets work (run.py translates them to
  `--target-jobs ... --force`; `--target-jobs` requires the `RULE:W=C` form,
  a bare rule name crashes its parser). run.py's
  `_expand_wildcard_rule_targets` auto-expands bare names: scanpy_auto /
  scanpy_advanced / scanpy_merge -> `tissue` x `counter` from
  `Params.scanpy.tissue_samples` + `Params.workflow.counters`, scanpy_qc ->
  `sample_id` x `counter`. The axes are read from the GENERATED raw.json
  (input_json), NOT the config/<W>.json template — the template's
  tissue_samples is empty; run<Workflow>() fills the real mapping into
  raw.json at dispatch. Unknown bare rules pass through unchanged with a
  warning; extend the `needs` table there when adding new wildcarded rules.
- Two rules producing the SAME per-sample output path under DIFFERENT modes
  (a pooled batch rule and a per-pair rule both writing
  `{outdir}/{sample_id}/{sample_id}.cnr`) must gate each other's OUTPUT
  declarations on the mode config, not just node.py registration: both
  declared = ambiguous producer, and an empty `expand(...)`-based
  declaration for the inactive mode is the legal off-switch — but the
  disabled branch must yield `[]`, NEVER `""` (empty STRING is job-build
  fatal: "use an empty list instead of an empty string"). A rule that
  builds its own input path strings from `wildcards` inside `input:`
  lambdas should instead reference a module-scope OUTPUT template (plain
  string with wildcards) — hand-assembled f-string paths that
  `.replace()` wildcards inside the lambda work but are a second source of
  the same path; prefer reusing the declared output pattern constant.
- A meta column consumed by a workflow (assay → tool method, strain →
  per-pair resource) must be parsed by EVERY `MetadataUtils.prepare_*_meta`
  path — new columns land as a shared `_parse_*` static helper called at
  every site (grep `samples_dict[sample_id].assay =` for the anchor set;
  fastq/bam/pacbio/ms/fastq_dir each assign it). A column parsed on only
  the fastq path silently disappears for BAM-based workflows, and
  design-gated analyses register nothing with no error. Template
  (`assests/test/meta_<W>.tsv`), generator (`assests/test/gen_meta.py`
  columns + `--<col>` flag), and filling guide (`meta_tsv_filling.md`)
  update in the SAME change as the parser — the user treats the template
  header as the column spec (an unfilled optional column left empty in the
  template is also read as an endorsement of "leave blank"; fill it with
  the correct value when the samples' biology is known). When wiring a NEW
  per-sample column into node.py derivation (e.g. strain → `pair_strains`),
  derive from the designPairs' EXPERIMENTAL sample only — the
  normal/control side does not drive the analysis resource. A scripted
  sweep inserting the new assignment after every anchor site must
  re-derive each site's indent from its PRECEDING line and reopen the
  replacement with it — a replacement that drops the captured indent
  de-indents the anchor line of every site and py_compile fails at the
  FIRST one while later sites are still wrong; run py_compile after the
  sweep and grep each site's first column.

- Conditional logic (which module to load, which `use rule` to import) lives
  at subworkflow level; conditionals that gate rule DEFINITIONS belong
  nowhere — outputs decide execution.
- A new rule that consumes an intermediate no registered target requests
  must register that intermediate TOO: node.py registration IS the flow
  control, so an unrequested intermediate (an `_de.h5ad` nothing else asks
  for) never materializes and the new rule's DAG leaf quietly never exists.
  When registering the new output, register its unregistered prerequisites
  in the same loop. Same law for DECLARED outputs: every directory/file a
  rule's script writes is a declared `output:` — products left undeclared
  (a TE-enrichment subdir written inside a multi-step script) are invisible
  to the DAG, never get registered, and can additionally be wiped by another
  rule's `directory()` output on the same path. Audit template for a
  multi-step script rule: list every directory its main() writes, diff
  against the rule's `output:` block, and declare + register the missing
  ones — a script that "succeeds" while its side products stay unregistered
  is the default failure, not an edge case.
- Snakemake parses the snakefile once per invocation: a run in flight uses
  its parse-time snapshot, so wiring edits land only on the NEXT run. A
  dry-run failing with `Directory cannot be locked. Another Snakemake
  instance is running` means the user has a live run — check `ps` before
  diagnosing breakage, and do not delete locks under it.
- `_require(value, key, tool="")` lives in `modules/common/common.smk`,
  defined ONCE — every module gets it through its own `include:` of
  `common/common.smk`, so never redefine it per snakefile. Include paths
  resolve relative to the INCLUDING file's directory: `../../common/common.smk`
  from a family subtool `modules/<fam>/<x>/<x>.smk`, `../common/common.smk`
  from a single-level `modules/<tool>/<tool>.smk` — match the depth or the
  parse dies with FileNotFoundError on a path that looks right.
  Call sites pass the module name as `tool`, keeping the error
  `Missing reference file for <tool>: set '<key>' in the workflow config
  JSON, then rerun.` self-identifying; the dotted key doubles as the
  section hint, so no per-module message variants are needed.

- Wiring a GROUP-LEVEL analysis module (per-contrast significance, cross-sample aggregation) that consumes per-sample artifacts follows the mods/sigtest recipe: (1) an engine script builds ONE long table over all samples (feature id format must be a parseable region key like `chrom:start-end|name` if a downstream BED split is planned); (2) the test module runs per `{contrast}` wildcard, contrast list derived in node.py from group_pairs and WRITTEN BACK into the config (`Params.<mod>.contrasts`) because the module's `_result` panel expands it at parse time — a contrast axis that exists only inside node.py never reaches the module; when contrasts compare DIFFERENT group pairs, write a per-contrast param map (`groups_by_contrast`, `{contrast: [g1, g2]}`) into EVERY module whose rules read it — the test module's Params AND the producer module's postprocess rules (grep each consumer .smk for the key to find all readers); one global `groups` pair silently tests the wrong groups on every contrast but the first, and a reader left unfilled silently falls back to first-two-groups on multi-group designs; (3) when the user wants the significant objects separated for follow-up visualization, a small split script in the PRODUCER module (running off the test module's output files, never its code) emits them as BOTH a stats TSV and a BED4 (score=p) shaped for the consuming tool's region input (regionplot's `Params.regionplot.regions` takes that BED verbatim) plus a remainder TSV so sig+rest==total is auditable — and the postprocess products (significant_objects/top_loci) are written into the TEST module's output tree, same `<test_dir>/<contrast>/` as its tables: outputs are classified by their DATA, not by the producing module (user-mandated), so one contrast's every artifact sits in one directory; (4) register per-contrast outputs under the gate in `run<Workflow>()`, run module conda on an EXISTING SIF that already carries the engine's deps (probe with `apptainer exec <sif> python -c 'import ...'`) instead of provisioning a new env. Every knob the user might tune lands on all four config surfaces in the same change, but in the Params block of the module that CONSUMES it, not the one that produces the data — producer block carries what to quantify over which regions (region_axis, mod_type, min_fibers), consumer block carries how to test (te_levels, feature_col, method, correction); a test-level knob parked in the producer's block reads as a data-shaping option and misleads. When the user asks why they cannot configure X, the answer must be the Params path, not a code edit.
- BEFORE building a group-level aggregation module, confirm the REGION AXIS is what the user wants tested — the natural first scaffold (this workflow's peak set) is not always the biological object. Ask in the user's terms when they name the objects of interest (e.g. "转座子的甲基化差异" means the axis is TE loci from `genome.repeat_bed`/rmsk TE BED with family/class columns, not FIRE peaks). If the axis must change, prefer adding a config switch (`region_axis: fire_peaks | te_loci`) over a new module when the aggregation engine already takes its region BED as a parameter; the real design work is then the axis-specific semantics: locus-vs-family granularity (millions of mostly-uncovered loci lack power — family-level collapse, weighted by per-locus covering fibers, is the standard for TE methylation studies) and per-metric numerators/denominators (accessibility = MSP fibers / covering fibers, a different aggregation than call counts per fiber). Discussion-before-code applies: when the user says 先讨论/不要修改, present options and open questions, change nothing.
- Testing a significance chain against real data slices: sigtest's sample mode needs >=2 replicates per group — a two-sample two-group design legitimately skips every feature ("Each group must have at least 2 data points"), which proves the wiring but not the significant branch. Fabricate one `_rep2` row per sample with small noise AND plant ONE strongly-differentiated feature to exercise the significance path; with few true effects among many features, BH correction legitimately moves p_adj above alpha — assert the ARITHMETIC (p_value small, p_adjusted = p*n/rank, sig+rest==total) rather than expecting significant=True.
- An engine script aggregating multi-GB per-sample BED12s into a cross-sample table must be verified on REAL production slices, not synthetic fixtures: cross-check one region's value against the existing matrix producer's output for the same region (identical denominator convention = identical value), and remember head-slices of sorted BEDs cover different genome windows per sample — shared-region verification needs a common peak set fed to both samples.
- Verify hand-written joins against the repo's own parser, not a fresh
  hand parse: BED12 block arithmetic (blockStarts/blockSizes relative vs
  absolute) and short-row variants are exactly what
  `FiberlibUtil.read_bed`/`iter_blocks` already normalize — an independent
  hand parse in the test harness hits IndexError on rows the library
  handles and wastes a round trip. Count with the library, compare
  numbers.
- Long sweeps (multi-M anchor BEDs x per-sample BED12 streams) blow past
  interactive cell timeouts: launch the engine as a detached subprocess
  writing to a log file, then poll `pgrep -f <script>` in later calls and
  read the log tail — the engine's own INFO lines (loci covered per
  sample, table written) are the progress report.
- A reference BED used as ChromSweep ANCHORS must be coordinate-sorted
  `sort -k1,1 -k2,2n` (the sweep contract); annotation beds lifted from
  another assembly routinely are NOT (adjacent-pair scan finds thousands
  of inversions), and ChromSweep raises mid-stream. Engines taking an
  anchor BED should sort defensively: adjacent-pair check, then an
  external `LC_ALL=C sort` into a tmp_dir-cached copy (reuse when newer
  than the source), pass the sorted path to the sweep — never mutate the
  reference in place.
- n=2 per group is a STATISTICS FLOOR, not a wiring bug: Mann-Whitney's
  minimum achievable p is 0.333 and t-test's ~0.056 BEFORE any multiple-
  testing correction, so a two-replicate design can never produce a
  significant feature no matter how strong the planted effect. When a
  significance chain shows all-ns with n=2, verify the arithmetic
  (p_value at the floor, means separated) and report the replicate
  count as the cause — do not debug the wiring. State the required
  replicates at design time. The floor applies only when the data
  points ARE replicates: a design that makes each UNIT a data point
  (one row per covered locus x sample, feature column =
  family/subfamily) has n = covered units per group and stays testable
  down to ONE replicate per group.
- A per-locus/pert-feature test on millions of units is not just slow,
  it has no power (one value per sample per unit, n = replicates, vs a
  massive multiple-testing burden). Two-level designs keep statistics
  ONLY at the collapse level (family/subfamily weighted mean per
  sample, coverage-weighted so high-fiber units dominate; units under a
  min-coverage gate excluded from that sample's mean, not zero-filled);
  the unit level is a RANKING (|group mean diff| within significant
  families) feeding a browsing shortlist (regionplot BED). Name the
  outputs accordingly (top_loci_of_significant_subfamilies, not
  "significant_loci") — locus rows carry no p-value and must never be
  reported as locus-level statistics.

## Multi-workflow module fan-out (one module, N subworkflows)

Wiring one standalone module into every workflow that produces its input
(a regionplot-style consumer over all bigwig-producing workflows):

1. **Inventory first, by producer not by name**: grep subworkflows for the
   module families that WRITE the input artifact (`igv`'s `wig`, deeptools
   `bamCoverage`, `bedtools` plus/minus bw, family `track/`) and read each
   rule's `output:` to record the concrete `{dir}/{sample}/{sample}{suffix}`
   layout — the consumers' layouts are usually IDENTICAL, and one config
   contract (`tracks: [{label, dir, suffix}]` + `samples`, expanded by the
   module smk) covers all of them. Config carries sample NAMES and
   dir/suffix, never resolved file paths (repo rule).
2. **Subworkflow side**: one scripted insertion per workflow — anchor on the
   producer's `use rule ... as <Wf>_<x>` line (unique per file), assert
   count==1 per anchor, skip files already referencing the module
   (idempotence). Watch the forward-reference trap above, and use each
   file's OWN idiom for optional config (some have `genome_ref`, some read
   `config.get("genome",{}).get("gtf")` flat, some use a per-genome nested
   lookup) — a shared template block pasted everywhere breaks on the file
   that lacks the variable.
3. **node.py side**: put the registration in ONE shared helper
   (`_register_regionplot` shape: gate check → required-key ValueError →
   auto-fill derived dicts (group map from `SampleInfo.group`, hand-filled
   config wins) → formats normalize → parse the user table (regions BED)
   to enumerate wildcard values → return the outfile list). Each
   `run<Workflow>()` adds ONE call with its own sample list before its
   `datajson["outfiles"] = outfiles`. The panel-name parsing in the helper
   must mirror the module smk's parsing rule (col4-or-`chrom_start_end`,
   sanitize, dedupe) character-for-character — divergence registers targets
   no rule can produce.
4. **Config side**: add the gate block (default `enabled: false` + null
   `regions_bed`) and the `env` map entry to every workflow template in the
   same change. Workflow-level schemas usually leave `Params` and `env`
   unconstrained — verify before assuming a schema edit is needed. When the
   write reformats the JSON, verify SEMANTICALLY: flatten old vs new
   (dot-joined leaf keys) and diff — removed/changed keys must be empty;
   raw line counts say nothing.
5. **Verification matrix**: `run.py --test <wf>` for every touched workflow
   (a single FAIL with a NameError usually means the insertion-order trap in
   one file); gated dry-run on a copied raw.json per INPUT SHAPE (not per
   workflow) — flip `Params.<mod>.enabled=true`, append the outfiles the
   helper would register, `snakemake -n`, and read the gated job's `input:`
   list to confirm it consumes the intended producer outputs. The test
   suite leaves `test/<Wf>/raw.json` on disk right after a `--test` run —
   copy it out immediately rather than regenerating via a harness. Never
   aim a registration harness at the PRODUCTION outdir either —
   `run<Workflow>()` rewrites `raw.json` there, and test-time
   registrations from older code shapes linger into later gated dry-runs:
   a MissingInputException naming paths that do not match the current
   naming scheme is stale registration debris (clean the generated file;
   run.py rewrites it every launch anyway), not a wiring miss.

Environment note for running the suite: `conda activate` under this
host's shell can die with a TypeError traceback from the conda activator
(CONDA_* vars inherited from a foreign parent). Prepend the env's bin to
PATH with the CONDA_* vars unset instead:
`env -u CONDA_DEFAULT_ENV -u CONDA_EXE -u CONDA_SHLVL -u CONDA_PREFIX -u CONDA_PROMPT_MODIFIER -u CONDA_PYTHON_EXE bash -c 'export PATH=$HOME/miniforge3/envs/smk/bin:$PATH; python run.py --test <wf>'`.
