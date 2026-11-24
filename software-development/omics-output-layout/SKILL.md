---
name: omics-output-layout
description: Use when redesigning Omics workflow output dir layouts.
version: 1.2.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [omics, layout, snakemake, disk, planning]
    category: software-development
    related_skills: [omics-pipeline-design, omics-script-engineering, workflow-container-runtime, partial-data-testing]
---

# Omics Output Layout Audit & Redesign

For the Fiberseq workflow specifically,
`references/fiberseq-layout-contract.md` holds the canonical-path contract
and config wiring map.

Turn "the output directory of workflow X is unsatisfying" into a measured
redesign plan the user reviews BEFORE any code change or data movement. The
deliverable is a plan document; refactor and migration run only after
sign-off.

## When to Use

- The user is dissatisfied with a workflow's output directory and asks for a
  redesign / 方案 to confirm first.
- An output tree is bloated, or the same large files appear in two places.
- A new workflow's layout is being designed (apply the principles, skip the
  migration sections).

## Procedure

0. **Small targeted changes skip the plan document — but ask, don't dig.** A
   request like "move deliverable X under <root>" or "restyle figure Y" needs
   immediate execution, not a redesign report. If the TARGET design is open
   (which path, which naming, which figure style), stop after one quick look
   at any reference the user named and ask ONE compact multiple-choice
   question ("1A 2B" granularity) — design taste is not discoverable, and
   digging through git history, upstream library source, or sibling projects
   to infer what the user wants is the failure mode they least tolerate.
   When the user hands a reference directory or file as the target, copy its
   structure, naming, and style literally (find the script that produced it
   and port its code); do not "improve" on the reference.
1. **Measure before proposing.** Numbers make the plan reviewable and are the
   evidence for every claimed saving:
   - `find <outdir> -maxdepth 3 -type d | sort` — full topology
   - `du -sh` on top-level dirs and per-sample dirs — where the bytes are
   - `df -h <disk>` — headroom for the migration
2. **Hunt duplication mechanically, don't guess.**
   - Same-named multi-GB files in two dirs: compare head and tail 8MB chunks
     (`head -c 8388608 f | md5sum`, `tail -c 8388608 f | md5sum`) — both
     chunks equal is sufficient identity evidence; full-file md5 is not worth
     the IO.
   - `ls -li` to distinguish hardlinks (same inode, free to keep) from real
     copies (pure waste).
3. **Trace each duplicate to its code root cause** — the symptom is bytes,
   the bug is in wiring:
   - Diff `node.py run<Workflow>` registered outfiles against the subworkflow
     `<Workflow>.smk` module `outdir` values; divergent paths for the same
     artifact make Snakemake generate it twice (once per path).
   - Grep rules that write a copy or re-derivation of an upstream big file
     into their own outdir, then grep the whole workflow for downstream
     consumers before declaring the copy unreferenced and safe to drop.
4. **Categorize the waste** so each category maps to exactly one fix:
   duplicated intermediates / backup copies (`.orig`) / dev-test artifacts
   under tmp / container caches / command-receipt `.sh` + `.tmp` litter in
   result dirs.
5. **Design the target layout** per the principles below — one canonical
   path per file.
6. **Write the plan** at `workflow/Omics/docs/<workflow>-output-layout-plan.md`,
   in the user's language (code identifiers stay English). Fixed sections:
   measured current state (numbers + duplication evidence) → target layout
   tree → engineering change table (file → change → problem eliminated) →
   migration table (action, source→target, space freed, mv vs gzip vs rm) →
   verification plan → open questions the user must decide.
7. **Stop at the plan.** Implementation and migration run only after the user
   answers the open questions.

## Execution (after sign-off only)

1. Back up production `raw.json` outside the output tree first; later checks
   compare against it.
2. Validate targets in a scratch outdir before touching production: re-run
   `node.run<Workflow>` with SampleInfo / CompareGroupPair rebuilt from the
   meta TSV into a scratch dir, then assert on the regenerated `outfiles`
   list that no target sits at an old-layout path and suffix changes are
   consistent (e.g. no bare `.fire.bed` once the output became `.bed.gz`).
3. Iterate `snakemake --dry-run --rerun-triggers mtime` against the scratch
   raw.json until the DAG builds — each MissingInputException is a real
   wiring gap (a module reading a path nobody writes, or a config key the
   subworkflow forgot to pass).
4. Edit order: subworkflow module configs → module `.smk` defaults +
   schema/JSON defaults → `node.py` target registration, keeping the dry-run
   green between landings so any break pins to one edit.
5. Migration script prints its mv/rm/gzip action list for eyeball review,
   runs mv → gzip → rm-last, records `du` before/after.
6. Regression: push a real small slice through the affected chain and
   compare row counts / checksums against pre-migration outputs.

## Layout principles

- `common/<N>_<step>/<sample>/` — numbered regenerable intermediates; each
  file has exactly ONE canonical location; no rule copies an upstream big
  file into its own outdir.
- Deliverables live in a domain-named dir per analysis family (e.g.
  `fiberseq_analysis/<module>/<sample>/`): when everything under a generic
  `results/` belongs to one family, name the dir for the family and strip
  the family prefix from subdirs. Keep sibling domain dirs (variation/,
  eccdna/, function/ …) at TOP level — do not consolidate them under the
  deliverables dir. Differential-analysis deliverables go directly under
  the output root in a `diff/<family>/` dir (e.g. `diff/abundance` for
  compositional DA, `diff/pseudobulk` for pseudobulk DEG) with
  `<group>/<counter>/` beneath — never buried in the producing module's
  intermediate tree (`common/<N>_…`). Deliverable FIGURE style:
  `references/deliverable-figure-style.md`.
- Deliverables dir holds tables/figures/small files only, small enough to
  tar and ship together with `log/` and `raw.json`.
- `log/` — run logs; the timestamped receipt HISTORY lives in the FLAT pool
  `<OUTDIR_ROOT>/log/cmd/` (no per-key subdirs) via the `RECEIPT_DIR`
  constant in common.smk, fed by every subworkflow's
  `"OUTDIR_ROOT": outdir` config entry; per the dual-write convention every
  rule also drops an un-timestamped copy of its command `.sh` in its own
  outdir.
- `tmp/` stays as the pipeline's tmp_dir (it IS config-controllable);
  `.snakemake/` stays at the output root because snakemake's cwd is the
  outdir — moving it needs `--directory` and affects every workflow.
- Output tree holds ONLY pipeline products. Manual analysis dirs move to a
  sibling dir OUTSIDE the tree; regression slices move to the repo's
  `test/data/`; dev-test debris under tmp/ is deleted, not archived in place.
- Compress huge uncompressed text intermediates (multi-GB BED) to bgzip when
  downstream readers can stream gz.

## Pitfalls

- **Registered targets vs module outdir divergence = silent double
  generation.** Snakemake produces the same artifact at both paths on
  different runs and both copies persist. Always cross-check node.py
  outfiles against subworkflow module configs.
- **Container caches land in the output root** when the snakemake workdir is
  the output dir (`.vep/ .cache/ .keras/ .config/ .parallel/` at top level).
  A global HOME/XDG redirect in the run wrapper does NOT work — the runner's
  container env is not the workflow's to control. Fix per-rule: inject the
  env var each tool honors (MPLCONFIGDIR for matplotlib, VEP_CACHE_DIR,
  RepeatMasker cache dir) pointing into `tmp/` subdirs, in exactly the rules
  that spawn the cache; clear the existing cache dirs once during migration.
  What no env var steers, document in the module README instead of pretending
  it is fixed.
- **Directory names lie.** A `results/` dir can hold tens of GB of haplotype
  BAMs while the actual results are a couple of GB — classify files by who
  consumes them, never by parent dir name.
- **Command receipts dual-write (user-mandated, codified in modules.md):**
  every rule writes its `.sh` receipt TWICE — an un-timestamped
  `<rule>_<sample>.sh` in its own outdir (overwritten each run, so the
  current command sits next to the results it produced and can be copied and
  re-run directly) and a timestamped copy in the FLAT pool
  `<OUTDIR_ROOT>/log/cmd/` (one pool per workflow output root, no per-key
  subdirectories — the filename carries rule+sample+timestamp, which is the
  uniqueness key). `OUTDIR_ROOT` is an uppercase common.smk constant
  (`config.get("OUTDIR_ROOT") or ROOT_DIR`, with
  `RECEIPT_DIR = OUTDIR_ROOT/log/cmd` makedirs'd once); subworkflows pass
  `"OUTDIR_ROOT": outdir` into every module config. Receipts in the outdir
  WITH timestamps pile up and dirty the deliverables; receipts in log/cmd
  ONLY leave the outdir unable to self-document; and receipts derived from
  each module's `logdir` SCATTER (logdir arrives as `<root>/log`,
  `<root>/log/sample`, or `<root>/log/group` depending on the caller) —
  the user rejected all three shapes across multiple rounds before
  specifying this exact design (variable name included), so treat it as
  fixed: a per-rule edit when extending, never a new abstraction. Remove
  `.tmp` siblings on success, and never place a receipt inside
  another rule's `directory()` output.
- **Same-filesystem `mv` is near-free; `cp` of multi-GB files is not.** Order
  migration mv → gzip-in-place → rm-last, dry-run the migration script
  (print the action list) before executing, and record `du` before/after.
- **After moving files, snakemake metadata still points at old paths** —
  plan a `--rerun-triggers mtime` pass (restore original mtimes on moved
  files if needed) so the DAG does not re-run heavy steps.
- **Only propose changes the workflow's own code controls.** Runner-owned
  behavior — snakemake cwd and thus `.snakemake/` placement, global container
  HOME — draws an immediate user veto; verify who owns a behavior before it
  enters the plan.
- **Cross-module inputs must be explicit config keys** (motif_dir,
  quant_dir, annot_dir, hap_dir …) whose VALUE references the producing
  module's `config["outdir"]` (e.g. `"quant_dir": fiberseq_quant_config["outdir"]`)
  — the path is then written exactly once and the wiring reads like the DAG.
  Deriving from a renamed `indir` breaks or silently reads stale paths. But a
  Snakefile executes SEQUENTIALLY: a config dict defined later in the file
  cannot be referenced by an earlier one (NameError at parse). When two
  branches both need a directory owned by a later-defined module (e.g. the
  phased-bam dir feeding both hiphase and an earlier analysis module), hoist
  it to a module-level constant (`phased_dir = ...`) defined before its first
  consumer and reference the constant everywhere.
- **Check the tool exists in the rule's container before wiring it in.**
  bgzip/tabix ship in the samtools env, not every module env; switching a
  rule's output to bgzip can mean switching that rule's `conda:`/`container:`
  to the env that has the tool.
- **A suffix change (.bed → .bed.gz) must land everywhere at once:** the
  producing rule's output, every consuming rule's input declaration, and the
  node.py registered target — grep the workflow for the bare suffix to catch
  stragglers, and confirm every downstream reader streams gz transparently
  (open_maybe_gzip / ChromSweep style) before the switch.
- **A dry-run DAG proves wiring, not content.** Regression-verify layout
  changes with a real small data slice through the affected chain, comparing
  row counts / checksums against pre-migration outputs.
- **Never pipe a long migration run through `head`/`tail`** — the consumer
  exits after N lines, SIGPIPE kills the migration mid-list, and a
  half-migrated tree looks done. Run it logged to a file (`> migrate.log
  2>&1`) via the terminal tool's tracked background mode, and make the
  migration script IDEMPOTENT (rebuild its mv/rm action list from current
  disk state, skip already-done items) so a killed run is completed by
  simply re-running it.
- **Archiving pass must scan BEFORE renames** (receipts/.sh/.tmp sweeps glob
  paths that a later `mvdir` will move) or run a find-based sweep over the
  final tree afterwards; a receipt stranded in a renamed dir defeats the
  log/cmd/ consolidation.
- **bgzip atomicity + index naming**: write `x.gz.part`, tabix it, then `mv`
  to `x.gz` — but tabix on the `.part` name emits `x.gz.part.tbi`, which
  must be renamed to `x.gz.tbi` alongside.
- **A design the user has already rejected stays rejected.** When a
  convention (receipt location, variable shape) was specified after the
  user reverted earlier attempts, do NOT "improve" it back into a helper or
  a different derivation on a later visit — re-read the landed convention
  in modules.md / the skill BEFORE proposing, and treat prior rejected
  shapes (logdir-derived paths, per-key subdirs, helper functions wrapping
  it) as closed. Restating the user's own settled decision as a new idea
  reads as not having listened.
- **Modules.json/schema pairs lag behind new rules.** A rule added to a
  module .smk also needs its Params defaults in `modules/<m>/<m>.json` and
  its type entries in the module's flat schema — hand-built harness
  configs never load those files, so the gap only shows on the next real
  run. Same audit applies in reverse when wiring an external script into a
  module: copy the script, add the rule, register targets in node.py
  (including targets nothing else requests — e.g. a DE h5ad nobody
  registered that the new rule consumes), update BOTH json pairs, and
  validate with `SchemaValidator`.
- **Ad-hoc analysis outputs from session tooling still belong in the
  workflow's output tree when they are deliverables.** A one-off analysis
  script run outside snakemake (e.g. a MEI classification over a merged
  SV VCF) writes into a named dir under the analysis family's root
  (`variation/germline_sv_analysis/<comparison>/mei/`) — NOT into
  `tmp/` (dev debris) and NOT into a manual dir outside the tree (the
  next consumer will look under the comparison dir). Its reusable
  engine script lives in the module's `bin/utils/` so a later rule can
  wrap it; only the session-specific outputs land in the tree.
