---
name: omics-comparison-design
description: Use when authoring an Omics design JSON (run.py --design).
version: 0.1.0
author: Hermes Agent
license: MIT
tags: [bioinformatics, omics, snakemake, design-json, deseq2, sccoda]
metadata:
  hermes:
    tags: [bioinformatics, omics, snakemake, design-json, deseq2, sccoda]
    related_skills: [omics-meta-tables, meta-tsv-filling, omics-workflow-data-prep]
---

## When to Use

- The user asks for a comparison/design JSON for an Omics run
  (`run.py --design`), e.g. "生成 design json" for a meta table.
- A design JSON must be checked, fixed, or re-derived (direction flips,
  new contrasts, multi-group entries).
- Multi-factor / multi-comparison designs a per-sample design column
  cannot express (role flips across comparisons).

# Omics comparison design JSON (`run.py --design`)

Author or validate the experiment comparison design model
(`sample_params.design` shape) that drives all Omics differential-
comparison outputs (pseudobulk DE, sccoda, SV/TE comparisons). Template:
`workflow/Omics/assests/test/design_example.json`; loader: `run.py
--design <file>`; parser truth:
`MetaUtil.build_design_model_pairs()` (same strictness as rule-layer
`common.smk::comparison_design()`). Per-workflow schema for the embedded
`sample_params.design` block: `config/<Workflow>.schema.json`.

Retired entry points — never author them: meta design column pairing
(retired fallback), `run.py --comparison` JSON, and the legacy contrast
trio `Params.sv.comparisons` / `Params.DESeq2.group_pairs` /
`Params.function.group_pairs` (removed; hand-fills there are ignored).

## Procedure

1. Read the template and the target workflow's schema design block first;
   the shape is NOT free-form. `_`-prefixed keys are comments, skipped by
   parsing and validation.
2. Map the meta to scopes and groups:
   - scope key = the samples' `tissue` attribute, matched EXACTLY
     (case-sensitive, e.g. `Uterus`); no `tissue` column → one scope
     `UNKNOWN`.
   - register one group per condition: `{组名: [sample_id, ...]}` per
     scope. Group names come from the meta `group` labels but must be
     filesystem-safe — they land in output dir names, so multi-labels like
     `ovariectomy,youth` become `ovariectomy_youth` (no commas/spaces).
   - one data_type per group; one tissue per group == scope key; sample
     names must resolve (name spanning data_types → `sample_id|data_type`).
3. Write one `comparisons` entry per requested comparison:
   `{对比名: {groups: [ordered names], ref?, coding?}}`. Take the user's
   listed order literally as `groups` — FIRST = 参照/对照, derived
   contrast name = `{ref}_vs_{test}`. A 2-group entry is a plain pairwise
   (coding irrelevant). For >2 groups pick a coding (table below).
   `tests: ["pairwise"]` declares the consumed test kind.
4. Check derived `{ref}_vs_{test}` names are unique across ALL scopes and
   entries (the parser raises on collision). Per-scope generic group names
   (`youth`, `middle_age`) collide across tissues when both derive the same
   contrast — rename groups or change order deliberately.
5. Validate against the real meta with `scripts/validate_design.py`
   (see below), then report the derived contrasts back with the direction
   convention so the user can flip any order.

## Codings (`comparisons.<name>.coding`, default `consecutive`)

| coding | pairs (A,B,C in groups order) | derived names |
|---|---|---|
| `consecutive` | adjacent, earlier = ref: A vs B, B vs C | `A_vs_B`, `B_vs_C` |
| `vs_ref` | ref (= first or `ref`) vs each other | `A_vs_B`, `A_vs_C` |
| `all_pairs` | every ordered pair, earlier = ref | `A_vs_B`, `A_vs_C`, `B_vs_C` |
| `helmert` | k-th vs pooled previous groups | ref side `prev_mean` |

Consumers: DE (pseudobulk etc.) always gets the pairwise expansion (DE
has no multi-group object); sccoda native keeps multi-group entries
as-is with the FIRST group as baseline column — put the baseline first.
Per-sample designPairs derive only from 2-group entries (each exp sample
with the FIRST control sample).

## Validation (`scripts/validate_design.py`)

```bash
python3 scripts/validate_design.py \
  --meta /path/meta_scRNAseq_x.tsv \
  --design /path/design.json \
  --workflow scRNAseq --outdir /tmp/design_validate
```

It runs `MetadataUtils` (the real parser) on the real meta and prints the
derived group_pairs/designPairs. Any semantic error raises `ValueError`
naming the offending key (scope vs tissue mismatch, unresolvable sample,
mixed tissue/data_type in a group, two groups claiming one sample in an
entry, ref ∉ groups, bad coding, derived-name collision). Success = every
requested contrast printed with the right sample membership.

## Pitfalls

- Derived `{ref}_vs_{test}` names must be unique ACROSS scopes, not just
  within one — the collision check is global and raises with both
  offending entries named.
- Scope keys are case-sensitive tissue values (`Uterus` ≠ `uterus`); a
  mismatch raises only at validation, not at JSON load.
- Direction = `groups` order, first = 参照. When the user lists "A vs B"
  lines, follow their literal order and REPORT the derived names; never
  silently reorder to a "control first" convention.
- Group names become output names (pairwise key
  `{对比名}.{派生名}`, `da_sccoda_{key}`, DEG dirs) — sanitize commas and
  spaces.
- `MetadataUtils.run()` physically concatenates multi-lane fastq files
  (minutes of I/O per multi-lane sample) before deriving pairs — the
  validation script stubs `MetadataUtils._merge_files`; a plain run()
  just to check a design times out.
- helmert derived contrast names are `prev_mean_vs_<test>` (ref side
  first) in both layers — wire keys and MetaUtil pairs agree.
- User's "A vs B vs C" for 3 conditions is ambiguous between consecutive
  and vs_ref; when the project has prior runs, grep the output tree for
  `*_compare_design.json` wire artifacts — they record the established
  contrast set, directions, and expansions (best evidence of intent,
  short of asking). Wire shape
  `{tissue: {contrast: {control_group_name, ...}}}` is generated output,
  never an input.