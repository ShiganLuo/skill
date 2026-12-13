---
name: fiberseq-workflow
description: "Fiber-seq pipelines with fibertools-rs and Snakemake."
tags: [bioinformatics, fiberseq, pacbio, chromatin, snakemake]
triggers:
  - user mentions fiber-seq, fibertools, FIRE, nucleosome calling, m6A prediction
  - user works with PacBio HiFi data for chromatin accessibility
  - user asks about ft predict-m6a, ft fire, ft extract, ft call-peaks
---

# Fiber-seq Workflow

Fiber-seq single-molecule chromatin accessibility analysis using fibertools-rs (ft).

## Tool

Always use the **container version** for CLI help, not system PATH (which may be outdated):
```bash
apptainer exec /home/<USER>/Database/env/fibertools/fibertools.sif ft --help
# v0.13.1 in container vs v0.8.0 on system PATH
```

All subcommands support `-t/--threads` (default: 8). Always pass `-t {threads}` in the cmd list.

## Workflow Architecture

Three-stage pipeline:

```
Stage 1: Prepare (per-read ops, no alignment needed)
  CCS BAM (kinetics) → ft predict-m6a (m6A + nuc + MSP) → ft fire (FIRE calls)
  Output: {sample_id}.fiberseq.fire.bam

Stage 2: Align
  fiberseq.fire.bam → pbmm2 align → {sample_id}.sorted.bam
  pbmm2 preserves MM/ML/aq tags through alignment.

Stage 3: Analysis (needs aligned BAM)
  sorted.bam → ft extract (separate bed12 per feature type)
             → ft call-peaks (FIRE peaks, needs pileup)
             → ft qc
```

### Why align after fire, not before

- `predict-m6a`: needs raw kinetics (IPD/PL tags), must be before alignment
- `fire`: per-read operation, doesn't need alignment
- `extract -r`: needs reference coordinates → requires aligned BAM
- `call-peaks`: needs pileup across reads → requires aligned BAM

### predict-m6a already adds nucleosomes

`ft predict-m6a` outputs m6A + nucleosome + MSP calls by default.
Only run `ft add-nucleosomes` separately when custom params are needed.
Control via `Params.fibertools.add_nucleosomes` in JSON config (default: false).

Nucleosome calling params are species-independent — nucleosome wrap length
(~147bp) is conserved across eukaryotes. Only adjust for edge cases:
very short fibers (reduce `--distance-from-end`), or unusually short
linkers in specific genomic contexts.

### SPRQ Chemistry Auto-Detection

Revio SPRQ chemistry (BINDINGKIT=103-496-900) produces m6A calls on-instrument.
Running `ft predict-m6a` on SPRQ data fails: "Model for BINDINGKIT=103-496-900 not available."

Detection strategy (priority order):
1. Check BAM @RG header for `103-496-900` (instant, deterministic)
2. Fallback: sample first 100 reads for MM:Z: tags via `samtools view | head -100`

```python
def _detect_m6a(bam_path: str) -> bool:
    """Check header for SPRQ kit, fallback to MM tag sampling."""
    import subprocess
    try:
        r = subprocess.run(["samtools", "view", "-H", bam_path],
                          capture_output=True, text=True, timeout=10)
        if "103-496-900" in r.stdout:
            return True
        r = subprocess.run(f"samtools view {bam_path} | head -100",
                          shell=True, capture_output=True, text=True, timeout=30)
        lines = r.stdout.strip().split("\n")
        return sum(1 for l in lines if "MM:Z:" in l) > len(lines) // 2
    except Exception:
        return False
```

When m6A detected: skip predict-m6a, symlink input → output, proceed to add-nucleosomes + fire.

### Conditional add-nucleosomes via input function

Priority: manual config > auto-detect. User explicitly demanded this.

```python
def get_input_for_ft_fire(wildcards):
    add_nuc = config.get("Params", {}).get("fibertools", {}).get("add_nucleosomes_manual", None)
    if add_nuc is True:        # manual: force add-nucleosomes
        return outdir + "/{sample_id}/{sample_id}.fiberseq.nuc.bam"
    elif add_nuc is False:     # manual: force skip
        return outdir + "/{sample_id}/{sample_id}.fiberseq.bam"
    else:                      # auto-detect m6A
        if _has_m6a(wildcards.sample_id):
            return outdir + "/{sample_id}/{sample_id}.fiberseq.nuc.bam"
        else:
            return outdir + "/{sample_id}/{sample_id}.fiberseq.bam"

rule ft_fire:
    input:
        bam = get_input_for_ft_fire
```

## ft extract: separate outputs, not --all

```bash
# ✅ Correct: separate bed12 files per feature type
ft extract -r input.bam --m6a m6a.bed.gz --nuc nuc.bed.gz --msp msp.bed.gz -c cpg.bed.gz

# ❌ Wrong: --all outputs tabular format, not standard bed12
ft extract -r input.bam --all all.bed.gz
```

Separate bed12 files → each is a standalone UCSC browser track (drag-and-drop).
`--all` is a tabular summary, not directly browser-compatible.

bed12 vs bedgraph: different purposes.
- bed12: single-molecule resolution (one fiber per line, block structure)
- bedgraph: aggregate signal/coverage (continuous values)
Convert bed12 → bedgraph with bedtools when aggregate views needed.

## Snakemake Module Pattern

Use a single `_bam_suffix` config for input flexibility. Subworkflow controls routing:

```python
# Module (fibertools_prepare.smk)
rule ft_fire:
    input:
        bam = outdir + "/{sample_id}/{sample_id}.fiberseq.bam"

# Module (fibertools_analysis.smk)
_bam_suffix = config.get("bam_suffix", ".fiberseq.fire.aligned.bam")
rule ft_extract:
    input:
        bam = indir + "/{sample_id}/{sample_id}" + _bam_suffix

# Subworkflow (Fiberseq.smk)
module fibertools_analysis:
    config: {"bam_suffix": ".sorted.bam", ...}
```

Do NOT create multiple suffix parameters (`_fire_input_suffix`, `_input_suffix`).
The subworkflow layer handles routing, not the module layer.

## Module Files

- `modules/fibertools/fibertools_prepare.smk` — predict-m6a, add-nucleosomes, fire
- `modules/fibertools/fibertools_analysis.smk` — extract, call-peaks, qc
- `modules/pbmm2/pbmm2.smk` — alignment (shared with other workflows)
- `subworkflow/Fiberseq.smk` — orchestrates the three stages

## Pipeline-wired vs ad-hoc analyses

Output-tree analysis dirs (e.g. `fiberseq_analysis/<topic>/`) mix pipeline
rules and hand-run analyses. A dir with its own `commands.sh` + `log/` and
local `*.py` scripts is a hand-run analysis that reuses module `bin/`
scripts — NOT part of the workflow. "纳入流程" means all three exist:
module `.smk` rule, subworkflow `use rule` wiring, and node.py outfile
registration. When asked whether an analysis is in the pipeline, check
those three; a commands.sh receipt is not a rule. Step-by-step wiring
recipe (contracts, config block form, node.py registration, gate pattern,
verification): `references/module-wiring-recipe.md`.

## Region quantification over custom BED sets

`quant_matrix.py` (per-region FIRE/accessibility/nuc matrix) and
`te_modification.py` (per-fiber mark density, cross-sample) quantify
`ft extract` bed12 outputs over any region BED without rerunning per-read
steps. Validated CLI recipes in `references/region-quantification.md`.

## BAM Naming Convention

Use descriptive suffixes so files are identifiable without checking path:
```
{id}.fiberseq.bam              — after predict-m6a
{id}.fiberseq.nuc.bam          — after add-nucleosomes (optional)
{id}.fiberseq.fire.bam         — after fire
{id}.fiberseq.fire.sorted.bam  — after pbmm2 alignment
```

pbmm2 supports `output_bam_suffix` config to control output naming:
```python
# In subworkflow pbmm2_config:
"bam_suffix": ".fiberseq.fire.bam",          # input
"output_bam_suffix": ".fiberseq.fire.sorted", # output (without .bam)
```
Default is `.sorted` (backward compatible). PacVar.smk and other workflows
that don't pass `output_bam_suffix` continue to get `.sorted.bam`.

## node.py ↔ Subworkflow Alignment

When refactoring Fiberseq.smk (renaming directories, splitting modules),
ALSO update `node.py::runFiberseq()`. See `references/node-py-subworkflow-alignment.md`.

## Interpreting coactuation output

Comparison figures for co-actuation results are a pipeline rule,
`fiberseq_coactuation_fig` (module `modules/fiberseq/coactuation/`): fig1
(per-group observed-vs-expected co-fire scatter + firing-set structure bars)
and fig2 (genome-wide -log10 q_CMH map) into `{outdir}/figures/`, plus
fig1c_nesting_counts.tsv and an auto-generated methods README.md alongside.
Inputs: the per-sample `.coactuation_pairs.tsv` tables + `genome.fai_index`;
two-group `Params.fiberseq_coactuation.fiberseq_coactuation_fig.groups`
({label: [samples]}, control first) auto-derives from a single meta contrast
in node.py. The engine (bin/coactuation_fig.py) filters on the engine's
`mapq_verdict` column (exclude = multi-mapping ambiguity) and carries a
verbatim ink-based text-overlap gate (from cell_communication/ccc_chain.py)
that fails the rule on any text collision.

`modules/fiberseq/bin/coactuation.py` tests whether pairs of FIRE peaks fire on the
same fiber more than the independence expectation (Fisher + BH FDR). Before
drawing ANY conclusion from its output (or a comparison between samples), run the
coverage audit in `references/coactuation-result-interpretation.md` — the pair
enumerator truncates at `--max-pairs` in input-file order, so output tables can
cover only a prefix of the genome. Report the tested fraction alongside findings;
conclusions like "no genome-wide co-actuation" are only valid within the tested
span. For genome-wide conclusions or a saturated independence null, redo
the analysis with the complete-scan + CMH-null stack in
`references/coactuation-reanalysis.md` (legacy-regression-validated
builders, nested-firing-set interpretation, MAPQ vetting procedure).

## Interpreting module figure output

When asked what a `fiberseq_analysis/<topic>/` figure or result shows: the
module README (`modules/fiberseq/<subtool>/README.md`) carries the canonical
图像结构与元件含义 + 看图要点口径 (modules.md mandate) — read it first and
keep the answer consistent with it. Ground each claim in the module `bin/`
engine code (what the statistic operationally is) and the plotting code
(which value each element actually draws — summary-fed boxplots can be
degenerate, |x| folds can overlay two series); when the summary pools
anchors/fibers, cross-check the per-unit TSV (e.g. nucpos
`*.nuc_offset_per_anchor.tsv`) before generalizing a pattern to single
genes, and report what the pooled view does NOT license. Full procedure
lives in the omics-script-engineering skill (its documentation-conventions
reference).

## Validating candidate findings in repetitive regions

Coverage-defined candidates in low-mappability regions (telomere/satellite
zero-coverage gaps, satellite-array length/copy-number polymorphism candidates)
stay 候选 until a four-axis evidence upgrade passes — depth-matched rescan,
read-level junction confirmation, depth-derived CN, mappability audit — behind
a reproduce-baseline self-check gate. Evidence tiers decide what wording is
allowed. Full checklist, tier ladder, BAM recipes and the pro/flash run split:
`references/repeat-region-candidate-validation.md`.

## Pitfalls

- **System PATH outdated**: ft v0.8.0 (system) lacks `call-peaks`; always use container v0.13.1
- **Over-engineering suffixes**: One `_bam_suffix` per module, not per-rule suffix params
- **extract --all**: Tabular format, not bed12. Use `--m6a`/`--nuc`/`--msp`/`-c` for bed12
- **Alignment timing**: Don't align before predict-m6a (kinetics tags may be modified)
- **add-nucleosomes**: Usually unnecessary (predict-m6a includes it), only for custom params
- **call-peaks needs sorted BAM**: The rule sorts internally, but input must be aligned
- **Missing -t in cmd**: All ft subcommands default to 8 threads, but must be passed explicitly via `-t {threads}` in cmd list
- **add-nucleosomes species-independence**: Nucleosome structure is conserved; default params work for all eukaryotes. Only adjust for edge cases (very short fibers, unusual linker lengths)
- **SPRQ detection**: Don't use `samtools view` alone (reads entire BAM, timeout on large files). Check header first with `samtools view -H`
- **MM/ML tags do NOT imply kinetics.** Delivered HiFi BAMs often carry base-modification tags (MM/ML) with the ip/pw kinetics arrays stripped or never generated (CCS without --hifi-kinetics). Before promising any kinetics-dependent classification (RASAM BrdU(+) calling for the replication module, predict-m6a on non-SPRQ data), census the tags over the first ~200 reads (`apptainer exec <fibertools.sif> samtools view <bam> | head -200 | awk -F'\t' '{for(i=12;i<=NF;i++){split($i,a,":"); t[a[1]]++}} END{for(k in t) print k,t[k]}'`); no ip/pw in the census = the analysis is infeasible on the delivery as-is, and the honest scoping answer is "need a re-CCS with kinetics or the raw subreads", not a workaround
- **replication (RASAM) module figure is empty when its input knobs are empty**: `replicating.png` with axes but no data means `Params.replication.labeled` (BrdU(+) read-name lists — produced OUTSIDE the module, see its README 边界声明) and/or `motifs_bed` were empty; pre-gate runs exit 0 with module log `labeled=0`/`motifs=0` and nan TSV rows. Current wiring hard-gates the module: with `labeled` empty node.py registers no outputs AND the subworkflow skips the `use rule` import, so `--forcerun Fiberseq_replication_run` fails MissingRuleException instead of writing empties (general pattern: the omics-script-engineering skill's snakemake-wiring pitfalls file). Figure labels use group names via `Params.replication.groups` ({group: [samples]}, CLI `--groups GROUP=SAMPLE[,SAMPLE]`, multi-sample groups label as `组名:样本名`); the TSV sample columns keep sample IDs
- **Per-hap output classification** (ft_split_hap / ft_extract_hap in common/5_phased_bam): `{hap}.bam`/`.bam.bai` are INTERMEDIATES (maybe_temp under Params.fibertools.keep_intermediates, NOT in node.py outfiles); `{hap}.m6a/nuc/msp/cpg.bed.gz` are REGISTERED DELIVERABLES (node.py outfiles) — never wrap them in maybe_temp. Mixing temp and non-temp outputs in one output block is legal (modules.md 已确认的前置事实)
- **Snakemake source cache**: Module imports may cache stale `.smk` code. If code changes aren't taking effect, clear `~/.cache/snakemake/snakemake/source-cache/runtime-cache/`
- **Cap-hit truncation in test enumerators**: scripts that enumerate then test (e.g. coactuation.py `--max-pairs`) stop at the cap in file order — later chromosomes are silently never paired. A log line "Testing N region pairs" equal to the cap means truncation; always compare output coverage (distinct chroms/coords) against the input peaks before generalizing or comparing samples. WHY: the enumeration breaks out as soon as the cap is filled, so coverage is a file-order prefix, never a random sample
- **Adjacent-peak co-actuation pairs**: significant pairs with gap <1 kb are usually one accessible domain split by the peak caller, not element–element coupling; only multi-kb pairs support coordinated firing
- **Redefining a panel's curve statistic (口径 change)**: before wiring code/README, simulate the claimed mechanism on synthetic data and confirm the statistic responds in the claimed direction. Two known-blind designs: per-fiber OLS residual SD absorbs the linear component of an accumulating random walk (flat curve under dispersion accumulation); per-slot dispersion over rank-assigned slots gets its direction INVERTED by fixed-window truncation + dense-fiber survivorship. Comparable cross-slot designs: complete-fiber sets (same fibers at every slot) or position-matched slots. WHY: a statistic blind or inverted to its claimed mechanism contradicts the user's real data indistinguishably from biology
- **MAPQ vetting gate for co-actuation pairs**: vet EVERY pair before delivery, not just those in annotated repeats — fetch reads spanning both units and exclude pairs with MAPQ median < 20 or no read anchoring outside a repeat block; repeat-locus signals at MAPQ ~1 with 0% flank anchoring are indistinguishable from multi-mapping artifacts and must be excluded from figures and conclusions (procedure + baselines: `references/coactuation-reanalysis.md`)
- **Definitional circularity of coverage-defined repeat findings**: never cite "the gaps all fall in satellite arrays" as support for a repeat-structure claim — the finding is defined where reads fail to map, which is where the repeats are, so the overlap is partly definitional; the load-bearing evidence is sample-specific-vs-shared differential + read-level junction confirmation (`references/repeat-region-candidate-validation.md`)
- **Depth confounding in zero-coverage runs**: run counts and run lengths scale with sequencing depth, so the shallower sample manufactures "sample-specific" gaps; downsample the deeper sample to the shallower's depth and re-scan before any specificity claim
- **Candidate wording cap with n=1 per group**: repeat-region polymorphism findings describe 个体间多态 only; "影响着丝粒功能或衰老表型" stays an open question (discussion) until multi-individual validation — present the evidence tier proactively when reporting such findings, do not wait to be asked whether it counts as support