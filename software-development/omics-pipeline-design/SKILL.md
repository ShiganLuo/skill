---
name: omics-pipeline-design
description: Use when extending Omics pipelines from published methods.
version: 1.0.3
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [omics, pipeline, design, literature, snakemake, planning]
    category: software-development
    related_skills: [omics-script-engineering, grounded-citations, snakemake-run-triage]
---

# Omics Pipeline Design

Turn "what analyses could/should this pipeline do" into a reviewable design
plan grounded in published methods and mapped onto the Omics repo's module
system. The deliverable is a plan document the user reviews BEFORE any
implementation — never a chat-only answer and never code written upfront.

## When to Use

- The user asks what downstream/extended analyses are possible for a pipeline,
  or says the pipeline stops too early.
- The user names papers to base analysis methods on and wants a proposal (方案)
  for review.
- The user rejects the current output-directory layout of a pipeline
  (duplication, disk bloat, mixed concerns) and asks for a redesign plan
  (方案) to confirm before execution — deliverable is the same reviewable
  plan document, with an inventory of MEASURED problems (du, duplicate
  md5s, orphan dirs) instead of a paper method inventory.
- Any pre-implementation design task in the Omics repo where the output is a
  plan, not code.

## Procedure

1. **Inventory the existing pipeline first.** Read the subworkflow `.smk` and
   the `node.py` registration function to state exactly where the pipeline
   stops (which outputs exist today). Grep `rule ` across `modules/` to build
   the reuse-candidate list. Check maturity before promising reuse: open each
   candidate's `.smk` — a one-line stub (e.g. a `# need test` comment) is NEW
   work, not reuse. The reuse sweep covers SIBLING workflows too: when the
   design consumes an artifact class another pipeline in the same repo
   already produces (an RNA workflow emitting per-sample VCFs that a DNA-side
   joint analysis wants), grep that sibling's subworkflow for the wiring
   before planning any new calling step — a module being wired in a
   subworkflow is not proof a given run produced its outputs, so verify the
   output dir exists in the actual run tree (or plan a targeted single-rule
   rerun). For a layout-redesign request the inventory is MEASURED,
   not read: `du` the output tree, search_files for duplicate/orphan
   artifacts, md5 head+tail chunks of suspected duplicate big files to prove
   same-content copies, and grep rule outputs vs node.py registered targets
   to find path mismatches that created the duplicates — every problem row in
   the plan cites a measured size, and the projected reclaim is a sum, not a
   guess. Classify the gap as producer-side or consumer-side: the requested
   analysis may need no new data production at all — only a new consumer
   module over artifacts the pipeline already emits (e.g. multi-sample
   region plots over existing per-sample bigWigs), which halves the plan
   and adds no producer rules. For a consumer-side gap, enumerate EVERY
   workflow that produces the artifact — grep `subworkflow/*.smk` for the
   producer wirings (`use rule wig`, `bamCoverage`, `.bw`/`.bigwig`
   outputs) and node.py for outfiles registrations — the user's standing
   scope rule is wire the new consumer into ALL of them in the same plan,
   not just the workflow that prompted the request. Inventory the env
   landscape in the same
   pass: for any tool/engine the plan will recommend, import-probe each
   candidate SIF (`apptainer exec --bind /data/16T:/data/16T <sif> python
   -c 'import x'`) — an env yaml's name certifies nothing about its python
   deps — and confirm the package exists in the registry (`mamba search -c
   bioconda -c conda-forge <pkg> --json`). An engine that needs a new env
   is a plan line item (new yaml + SIF build + config env-map key), not a
   footnote.
2. **Pull the papers' full text and extract their Methods sections** —
   Europe PMC REST + JATS parsing, see `references/europepmc-fulltext.md`.
   Capture concrete tools, versions, thresholds, and test choices per analysis
   item; a concept-level list ("motif enrichment") cannot drive module design.
3. **Build the method inventory**: one table per paper — method → tool/params
   → landing spot (reuse module / new module) → priority. Mark every
   paper-derived row with its citation id (grounded-citations ledger).
4. **Map to repo modules.** Follow the repo's own `modules.md` /
   `subworkflow.md` conventions for the engineering landing (one module per
   atomic step, `node.py` registers outputs per config switch, schema
   additions) — reference those docs in the plan, do not restate their rules.
   Granularity for cross-workflow consumers: a capability whose input
   artifact several workflows already emit (bigWigs, VCFs, h5ads) is a
   STANDALONE top-level module (sibling of `modules/track`), never a
   subtool of the family module that first prompted it — nesting it there
   frames a generic capability as workflow-specific and blocks the other
   workflows from reusing it. Before promising one generic input contract,
   verify the producers' layouts are isomorphic
   (`{dir}/{sample_id}/{sample_id}{suffix}`); one shape means one
   list-of-{label,dir,suffix} contract with the per-workflow dir/suffix
   filled in each subworkflow's module-config block (the decoil
   bw_dir+bw_suffix pattern generalized to a list).
   **Wrapper choice when the analysis spans TWO existing subworkflows'
   outputs** — decide by input state, not taste: every input already
   materialized on disk → a standalone consumer module (inputs declared as
   paths; snakemake consumes them with zero upstream rebuild); one side's
   inputs still raw (a delivery not yet run through its workflow) → a NEW
   subworkflow that `module` + `use rule`s ONLY the upstream chains the
   analysis needs (aligner → the calling step producing the artifact) plus
   the consumer module — never the sibling subworkflow wholesale (report/DE
   layers would rebuild and emit unwanted artifacts). Backfilling one chain
   of an already-run workflow is `run_module.py --module <m>` with indir
   pointed at the existing intermediate — not `run.py -w <workflow>`
   (whole-DAG rebuild, mtime-sensitive). Before promising cross-assay
   pairing (WES × RNA on "the same" samples), DIFF THE DELIVERY MANIFESTS:
   assays from one order often number samples with an offset (WES KSR-1/2
   vs RNA KSR-3/4), and a meta.tsv from a different batch (public SRR
   data) can masquerade as the pairing table — the correspondence comes
   from the delivery/experiment record, is enforced as an explicit
   per-sample file map (which doubles as the consumer module's config
   contract), and is verified at runtime by genotype concordance over
   germline het sites.
   **Composite-workflow result reuse (a chain assembled from subsets of
   sibling subworkflows, e.g. a joint workflow whose chains duplicate a
   Mutation and an RNAseq chain).** Prior runs' results are invisible to
   the composite DAG because artifact paths are workflow-scoped; fix it
   consumer-side, never by faking outputs. (1) Diff the path templates of
   each composite chain against its source workflow's — typically the
   only delta is a stable root prefix; a class whose template diverges
   beyond a prefix is not safely reusable by substitution. (2) Reuse
   injection touches only the two path-construction layers — the node.py
   run* f-strings that build per-sample file maps and the subworkflow's
   module-config dicts; modules are config-injection (indir/outdir in
   instance config) and need no change. (3) Resolve per sample ×
   artifact class: explicit manual override > declared source run whose
   parameter fingerprint passes > build in this run — the source run's
   raw.json is the fingerprint record (pairing design, panel-of-normals,
   targets, genome keys per class), and sample matching is exact-id only
   (source runs' sample sets differ; assays number with offsets). (4)
   Outfiles registration drives DAG pruning: classes resolving to
   external paths are consumed as plain inputs and their producer chain
   never enters the DAG, so partial per-sample reuse is free — no extra
   machinery. (5) Discovery is an offline human step: a probe tool lists
   candidate artifacts + fingerprint diffs from a named run dir, the user
   picks, the answer lands in config; runtime performs no directory
   scanning. Mechanism tables:
   `references/composite-workflow-reuse.md`.
   For output-directory redesigns (layout, duplication, disk bloat), use the
   omics-output-layout skill instead of this one.
5. **Write the plan document OUTSIDE the repo.** Default location
   `/data/16T/luosg/.hermes/docs/<topic>-plan.md` (user red line, stated
   2026-11: work-product docs are my working papers and must never land in
   the repo tree), in the user's language (code identifiers stay English).
   Write to `docs/` — a near-homophone `doces/` dir also exists from an
   early session and holds strays; plan documents accumulate in `docs/`
   (same rule as omics-script-engineering's 过程性文档 pitfall). EXCEPTIONS: the user explicitly naming a destination overrides this
 default; when the plan is a section-writing 构思 feeding a specific output tree
   (e.g. `output/<Project>/<Module>/N.N节写作构思.md`), it lives NEXT TO that
   output tree and is iterated IN PLACE — overwrite the single file on
   redesign, never stack _v1/_v2/_v3 siblings (they get deleted on sight).
   Fixed section shape:
   current state → per-paper method inventory → tiered module plan
   (P0/P1/P2 by value vs cost) → engineering landing table (reuse vs new) →
   phased implementation with acceptance criteria per phase → open questions
   the user must decide before implementation.
6. **Ground and verify** with grounded-citations: register each paper DOI at
   retrieval time, `render --replace-in` the Sources block, `verify` without
   `--min-coverage` (design docs score low by construction).
7. Stop at the plan. Implement only after the user reviews and answers the
   open questions.

## Pitfalls

- **Answering an analysis-possibilities question with a chat survey.** The
  wanted output is a reviewable plan document with module-level landing — a
  conversational list of methods gets redirected every time.
- **Promising reuse without opening the module.** Module directories that look
  reusable from their name can be empty stubs; verify rules actually exist.
- **Scoping a cross-workflow module to the workflow that asked for it.**
  The integration set is every workflow that already produces the input
  artifact, established by grep; a plan wiring only the prompting workflow
  gets corrected and replanned. The same scoping grep surfaces latent
  producers — artifacts written as unregistered intermediates (a coverage
  bw feeding another rule) or with registration commented out in node.py;
  requesting such a file pulls its producer rule into the DAG, which is
  legal but silently activates a deliverable the workflow never declared,
  so flag each one as an open question in the plan.
- **Promising an engine from reputation instead of probes.**
  X" without importing the engine inside X's SIF fails at the first real
  run, and a package absent from the channel fails at env build — one
  import probe plus one registry search settles both before the plan is
  written.
- **Concept-level method capture.** Design is driven by the details (versions,
  FDR cutoffs, minimum fiber counts); extract the Methods text, not the
  abstract.
- **Defining the design's "object" as the biological entity.** When the
  user asks what the analysis's 对象/inputs are, they mean WHICH FILES. The
  design doc's first layer is a data-object inventory — every input file
  consumed (with producing workflow + path pattern), every intermediate
  generated, every output — plus the join key stitching the two pipelines'
  artifacts (e.g. sample × locus × allele). The second layer is a METRIC
  DICTIONARY in which every judgment criterion carries provenance: [S]
  read from a named software-artifact column (file + column), [B]
  computed from a named BAM by a named tool, [D] derived by arithmetic on
  those. Structure the method section object → criteria → thresholds →
  label space (complete, with judgment order stated once at the state
  machine, not scattered) → aggregation. A classification scheme (Tier
  A/B/C, D1R6...) defined only on concepts — with no statement of which
  BAM each number comes from — reads as naive and is rejected. Same duty
  for borrowed gates: when reusing another pipeline's classification
  semantics, decode each of ITS terms into the local equivalent (a
  manual-review status becomes FilterMutectCalls' FILTER verdict on the
  DNA side, an artifact-filter chain on the RNA side) and state
  concretely what the "review" step re-checks.
- **Importing precision-measurement machinery into a coarse decision
  path.** Name the scientific basis of every method AND the decision
  granularity it protects; when they mismatch, drop it. Reference-bias
  correction (WASP-style allele-aware filtering) exists to measure 1–5%
  allelic imbalance over tens of thousands of sites; on a threshold
  classifier (AF/AD/DP cutoffs) it changes no label, and applying it to
  only one side of a cross-assay ratio (RNA VAF ÷ DNA VAF) introduces an
  asymmetry worse than the bias it removes. Relocate the method to the
  measurement step that needs it (ASE quantification) and record the
  uncorrected bias as a stated limitation.
- **Implementation before sign-off.** The open-questions section is the gate;
  do not start coding while key scope decisions are unresolved.
- **QC metrics carry data-type assumptions.** A QC module can run cleanly
  and silently mislabel inputs outside its tuning domain — the sex-check
  X/Y coverage ratio calls every transcriptome sample XX because Y genes
  are sparsely expressed in RNA. A QC step that produces a table is not
  evidence the metric is valid for the assay: check each wired QC metric's
  assumptions against the data type, wire the module's assay-appropriate
  mode (e.g. sexcheck `Params.sexcheck.data_type` marker-expression mode),
  and when validating a pipeline, compare QC calls against ground truth
  carried by the source record (GEO sample sex/labels), not just against
  file existence.
- **Writing sourced claims only in tables and then chasing `verify
  --min-coverage`.** Table rows don't count as prose sentences, so a fully
  grounded plan scores low on the coverage ratio — cite rows anyway and run
  `verify` without the threshold gate on plan docs.
- **Faking reuse with output-position symlinks.** Snakemake deletes a
  rule's outputs before rerunning it, so a symlink planted at a demanded
  output silently becomes a diverging real copy — and a symlink carries
  no provenance when the source run updates underneath it. Symlink only
  at input boundaries or as pre-staged cache in a producer's undemanded
  output slot (a forced rebuild overwriting it is correct semantics);
  inject paths for reuse instead.
- **Accepting a "every module must change" cost premise.** Trace where
  paths are actually constructed (node.py run* f-strings + subworkflow
  module-config dicts) before scoping a reuse design — modules read
  indir/outdir from config, so the injection surface is two layers, and
  a plan scoped as a module refactor is a far larger project than the
  problem needs.
- **Runtime directory-scan discovery of reusable results.** Guessing
  which prior run supplies an artifact injects unverified data silently;
  discovery belongs in an offline probe whose output a human approves
  into config, with existence + fingerprint validation at resolve time.
- **Promising migrations the pipeline cannot control.** A redesign may only
  reorganize what rules/config actually write (paths in `output:` blocks,
  config dirs, node.py registration, rule-written receipts). Moving things
  only the runtime controls (`.snakemake/` location — tied to snakemake's
  cwd; tool cache dirs written by containerized processes) belongs in the
  plan as an explicit non-goal with the reason, not as a line item.
- **Design-by-accretion across review rounds.** When the user rejects design
elements across rounds ("don't move X into Y", "no Z dir"), revise the plan
document to the final agreed shape and bump its version header — the plan
must read as ONE coherent design, not a stack of superseded ones. When the
scope itself widens (a single-workflow subtool becomes a cross-workflow
standalone module), RENAME the plan file to match: a workflow-scoped
filename on a cross-workflow plan misleads every later reader.
- **Config layout contract (config/*.json + generated raw.json).** Top
  level carries ONLY `outfiles`, `ROOT_DIR`, `tmp_dir`, `resources`, `env`,
  `Procedure`, `genome`, `Params`; every workflow-level field (indir,
  outdir, logdir, raw_files, samples, paired_samples, ip_samples,
  sample_data, aligner, counters, meta, ...) lives under
  `Params.workflow`; `genome` is always `{"default": <key>, "references":
  {<key>: {fasta, gtf, sex_chroms, index paths, ...}}}` and .smk files
  resolve it once via `genome_ref` — never read flat `genome.<field>`.
  node.py `_init_raw_json` / `run*` write sample and CLI-derived fields
  into `Params.workflow`, normalizing top-level CLI overrides
  (`--extra-args aligner=...`) into it (pop + write-back); module config
  dicts keep the module API (flat `indir`/`genome` keys) — adapt at the
  subworkflow boundary (see CoCulture.smk's `genome.get("references", {})`
  pass-throughs). Keep `config/<wf>.schema.json` in step: moved field
  specs under `Params.workflow`, genome specs as
  `references.additionalProperties`, plus `tmp_dir`/`ROOT_DIR`/`outfiles`
  defs. Subworkflows with no template in config/ (Population_genomics,
  spatial_transcriptomics) still read the legacy flat layout — migrate
  them when they get wired into run.py. When adding a workflow, deliver the
  full set in one go: subworkflow .smk migration, config/<wf>.json template
  (8 top-level keys + Params.workflow + genome default/references,
  verified-on-disk env SIF paths), config/<wf>.schema.json, a node.py
  run<Workflow> writer (outfiles mirroring the .smk fallback list, sample
  maps derived from meta with config-wins precedence), and the run.py
  WORKFLOW_DISPATCH entry — then smoke the run function against the
  invariant. When porting a sibling workflow's chain into another workflow
  (composite/extended workflow), the config sync is THREE surfaces: Params
  sections, Procedure tool entries, AND the `env` tool→sif table — a tool
  whose env key is missing resolves to the nonexistent stem fallback and
  dies with apptainer exit 255 at its first job, long after the copy looked
  complete.
- **Refactor-vs-run ordering.** When the user asks for a config-schema
refactor (e.g. moving file resources into the per-genome reference block)
and then orders the pipeline run, FINISH the refactor end-to-end — producer
(node.py config-fill), consumers (module .smk reads), subworkflow pass-through
dicts, template JSONs, AND the materialized run JSON — verify the
regenerated config carries the moved fields, and only then launch. Partial
refactors where one consumer still reads the old location fail at DAG
build on the next run. When the run exposes NEW failures (missing
reference resources like a species TE library or a sorted GTF), build
those resources BEFORE the relaunch so the rerun is not another
another discover-and-abort cycle: the repo convention is one shared famdb dir
with `<species>_te_lib.fa` beside the h5, and `<stem>.sorted.gtf.gz`+
`.tbi` siblings next to each plain GTF (build recipe: the
genomics-custom-genome-triage reference in the snakemake-run-triage skill).
