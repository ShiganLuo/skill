---
name: omics-module-runs
description: Use when running or testing one module via run_module.py.
version: 0.1.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [bioinformatics, snakemake, omics, module-run]
    related_skills: [omics-workflow-test, snakemake-module-config, single-cell-data-intake]
---

# Omics 单模块实跑(run_module.py 消费已有产出)

Run ONE Omics module against data already sitting in the output tree
(decontamination on a merged h5ad, cell_communication on annotated h5ads, …),
without a meta.tsv workflow. Whole-workflow runs: `omics-workflow-data-prep`;
test/gate runs: `omics-workflow-test`. Parameter semantics come from
`modules/<mod>/README.md` — read it first and never invent values for keys it
marks 必填无默认.

## When to Use

- The user asks to run a single Omics module (decontamination, cell_communication, …) on files already in the output tree.
- A module needs a hand-written config + run_module.py invocation instead of a meta.tsv workflow run.
- Delivering module outputs (tables/figures/corrected h5ad) into the pipeline output tree.

## Procedure

1. **Read the module README**: config keys, the CLI⇄config⇄default table, and
   the 验证/交付判据. For required keys without defaults (分析口径值), reuse the
   values the README records from this project's earlier trial runs, and state
   in the delivery which口径 was used. Changing a pinned 分析口径值 is the
   user's call: present the fork (keep vs change) with the measured numbers
   and wait for the pick before re-running.
   - Prefer the module's DEPENDENCY-FREE operating mode (no upstream
     annotation/reference input) unless the user asks for the richer mode —
     a mode that consumes an upstream product couples that product's
     granularity and errors into the result (e.g. annotation-driven
     decontamination sources subtract real shared lineage expression).
2. **Verify input contracts yourself before writing config** (h5ad layers/obs/
   barcode coverage, integer-counts contract, gene lists present in var). A
   contract mismatch otherwise surfaces at the END of a long run.
3. **Write the module config JSON** into the deliverable's `scripts/` dir, all
   paths absolute: the module template's top-level keys (`outdir`, `logdir`,
   `ROOT_DIR` = Omics repo root, `env`, `tissues`, per-file dicts) plus
   `Params.<module>`. Container resolution is
   `config["env"][<yaml stem>] = <SIF>` (sif() in common.smk).
   - Module schemas type-check strictly: where a schema key declares
     `"type": "dict"` but the README also accepts a file path, INLINE the dict
     in the config and keep the JSON file beside it as provenance — a string
     may fail schema validation.
   - Keep helper input JSONs (panels, gene sets) next to the config.
4. **Smoke-test first**: `run_module.py --test shell -o <scratch>` — schema +
   DAG validation and receipt generation without executing tools. Test mode
   DESTROYS declared outputs: script-only touch writes placeholder files over
   every declared output path and the cleanup then deletes whatever is there,
   real deliverables included. The outdir comes from the config, so smoke
   against a scratch COPY of the config with `outdir`/`logdir` rewritten to
   scratch — `--test` against a config whose outdir is the deliverable tree
   wipes the deliverables (outputs AND the rewritten receipt `.sh`). If it happens anyway, the engine is usually
   deterministic: replay the receipt .sh (test mode rewrites it with the
   current params) and verify regenerated tables against summary numbers
   captured earlier in the session.
5. **Launch via a replayable launcher .sh** in `scripts/`, as a background
   process escaped from the agent cgroup memory cap (long runs otherwise die
   SIGTERM at the cap):
   `systemd-run --user --wait --collect --unit <name> -p MemoryMax=64G bash <launcher.sh>`
   The wrapper is the tracked process, so background completion notify works.
   The launcher carries no credentials: LLM env lives in an interactive-shell
   preset (e.g. an `LLM <preset>` function in .bashrc), so wrap the launch as
   `bash -ic '<preset fn> && <command>'` — never inline keys or tokens into
   deliverable scripts, and note that sourcing .bashrc under systemd-run can
   print unrelated init noise.
6. **Verify against the module's 交付判据 before reporting**: every declared
   output on disk, run_summary.json sane, and the module README's validation
   checklist applied to the tables/figures. Report the口径 used. For long
   background runs, success = fresh outputs on disk (mtimes, files parse and
   hold sane counts) — a zero exit code is not evidence either way (init
   noise can top the log of a successful run; a wrapper can exit 0 around a
   failed inner step).

## Invocation facts (run_module.py)

- snakemake is not on the default PATH:
  `export PATH=/home/luosg/miniforge3/envs/smk/bin:$PATH`, and drop PYTHONPATH
  (`env -u PYTHONPATH`, or run under systemd-run whose env is clean) — Hermes
  venv pollution kills snakemake at import (omics-workflow-test pitfall 10).
- Without `--target`/`--samples`/`--rules` run_module exits with "No output
  patterns generated". `--samples`/`--rules` only expand `sample_id`/`genome`
  wildcards — for module rules keyed on other wildcards (e.g. `{tissue}`) they
  still generate nothing, so always pass `--target <outdir>/<tissue>/<product>`
  (exactly one target per call).
- `--sdm apptainer --singularity-args '<one token>'` — run_module.py's own
  `--sdm` is a BARE flag (store_const): `--sdm=apptainer` is rejected with
  "ignored explicit argument". The `--sdm=apptainer` single-token form is for
  the raw snakemake CLI only (its --sdm is multi-value and swallows targets).
  `--singularity-args` takes exactly one token (quote the whole `--bind ...`
  string) or snakemake errors "expected one argument"; bind paths from the
  config are auto-merged. Export `TMPDIR=/tmp` for the launcher — the agent's
  scratch TMPDIR leaks into containerized jobs that then die creating temp
  files (workflow-container-runtime pitfall).
- run_module writes the merged effective config to `<outdir>/<module>.config.json`
  — keep it as provenance next to the outputs. Run blocks write receipt `.sh`
  files (timestamped + a plain copy beside the outputs) — these are the replay
  record of the exact command.

## Re-running over existing outputs

- Before a re-run, snapshot the existing outputs to scratch and record md5s —
  the post-run byte-level diff IS the scope report ("只动涉及的产出并汇报
  清单" applies to re-runs too). Deterministic seeded rules reproduce
  byte-identical outputs; a changed output traces to a changed input/config.
- When a downstream table disagrees with its upstream source (sign/magnitude),
  compare generation timestamps before debugging code: a stale artifact
  consuming a regenerated upstream mimics a bug and the fix is the re-run.
- If intermediate outputs were deleted externally, target the module's done
  sentinel (`<outdir>/function/<module>/<module>.done`) in one call — snakemake
  rebuilds the whole dependency chain (base rule → diff → chain → judge) under
  it; a `--dry-run` first confirms which rules will execute.

## Delivery layout (user preference)

Deliverables go into the pipeline output tree, continuing the numbered step
dirs (`<root>/common/<N>_<step>/<tissue>/`); helper scripts + configs in
`<tissue>/scripts/`; statistical definitions, 口径 choices and literature basis
for delivered figures in a README.md beside the outputs. Nothing left in
scratch. Minimal figure set: every delivered figure must encode an effect or
process a reader can adjudicate — comparison layouts whose panels carry no
readable difference (e.g. paired before/after UMAPs drowned in layout noise)
get rejected or repurposed. Propose figure-set or figure-scheme changes as
numbered options with quantitative tradeoffs and wait for the pick before
building.

## Changing a module interface (knob add/remove, mode drop)

One change syncs every surface at once: engine CLI (argparse + engine
docstring examples), the smk (params wiring, cmd assembly, declared
outputs), the module template JSON, the module schema JSON, project configs
already using the module, and the module README parameter table. BOTH
schemas type the Params tree strictly — the module schema and the workflow
config schema (`config/<Workflow>.schema.json`) each need the new key or the
next run fails validation. Config-layer resolution (smk lambdas) is invisible
to the schema smoke: exercise the lookup once against the real config with
fake wildcards (one overridden tissue, one plain) and compare resolved values
before launching. Removing a mode also means scrubbing its prose — an input-table row or CLI example
carrying the dead flag fails on replay. Verify with the scratch-config
smoke (step 4) and check the generated receipt .sh contains exactly the
final command shape; the deliverable's receipt must stay replayable against
the current engine, so rewrite it after interface changes (never while a
run is executing that file — bash reads scripts lazily).

## Run sheets

- `references/decontamination-runs.md` — decontamination module on scRNA-seq
  merged h5ads: label-free-only engine (annotation input removed),
  analysis口径, validation panels design, over-subtraction audit, delivery
  判据 checklist.