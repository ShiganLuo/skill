---
name: omics-design-json
description: Use when generating Omics design JSON (run.py --design).
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [omics, design-json, snakemake, scrnaseq, comparisons]
    related_skills: [omics-meta-tables, public-sequencing-data-download]
---

# Omics design JSON authoring

Author the experiment-comparison design JSON loaded with `run.py --design`
(shape = `sample_params.design`) for an Omics run: `{scope: {groups,
comparisons, tests}}`. This is the single comparison-design entry (the
meta `design` column pairing is a retired fallback). Validation lives in
`MetaUtil.build_design_model_pairs` (same strictness as rule-layer
`common.smk::comparison_design()`). Deliverable is a JSON file next to the
project's meta (e.g. `data/scRNAseq/design_<project>.json`).

`templates/design_template.json` is a clean skeleton; validate with
`scripts/validate_design.py <meta.tsv> <design.json>` before delivering.

## When to Use

- The user asks to generate/author a design JSON for an Omics run
  ("生成 design json", experiment comparisons for run.py --design).
- A comparison design must be checked, re-ordered, or validated against a
  meta before a run.

## Procedure

1. Read the meta TSV. Scope keys are the samples' `tissue` attribute,
   verbatim (case matters: `"Uterus"` ≠ `"uterus"`); with no `tissue`
   column the whole design is one scope `"UNKNOWN"`. Samples register as
   sample_id strings (use `<sample_id>|<data_type>` when one name spans
   data_types).
2. Settle the contrast set AND directions before writing. The user's
   comparison phrasing ("A vs B, X vs Y vs Z") gives sample sets, not
   direction. Check the project's earlier run artifacts for established
   contrasts and control/experiment orientation — wire files like
   `output/<project>/**/te_fraction_compare_design.json`
   (`{tissue: {contrast: {control_group_name, experimental_group_name,
   control_samples, experimental_samples}}}`); a chain there also settles
   the coding of multi-group phrasing (chain ⇒ consecutive). Control is
   the untreated/normal/young baseline unless the user says otherwise.
3. `groups`: `{group_name: [sample_id, ...]}`. Name groups after the meta
   `group` column condition tokens (comma multi-labels joined with `_`).
   All samples of a group share the scope's tissue and one data_type. When
   the same semantic contrast recurs across scopes, qualify the labels
   with the source/tissue prefix (e.g. `luanchao_youth`, `zigong_youth`) —
   see the derived-name pitfall.
4. `comparisons`: `{name: {groups: [...], ref?, coding?}}`. List the
   CONTROL GROUP FIRST, experiment second — every entry. `name` joins the
   output naming (pairwise key = `<name>.<ref_vs_test>` →
   `da_sccoda_<key>`, DEG dirs), so keep it short and semantic
   (`age_effect`, `ovariectomy_effect`, …). Two-element `groups` need no
   `coding`; 3+ element entries state it explicitly: `consecutive`
   (adjacent chain, former = ref), `vs_ref` (each vs `ref`, default first
   group), `all_pairs`, `helmert` (ref side named `prev_mean`). sccoda's
   native view consumes multi-group entries whole — first group =
   baseline bar.
5. `tests`: `["pairwise"]` (the only consumed kind; omnibus/trend are
   reserved declarations).
6. Schema fields only. State design rationale in chat, never in the JSON.
7. Validate: `scripts/validate_design.py <meta.tsv> <design.json>` (needs
   a python with pandas). Report the derived contrasts
   (control_vs_experiment) and have the user confirm directions.

## Pitfalls

- Derived contrast names (`<ref_group_name>_vs_<test_group_name>`) are
  unique per CONTENT globally (MetaUtil.build_design_model_pairs): the same
  name resolving to different samples — group names reused across tissues
  (both `youth_vs_middle_age`) — raises "same name, different samples";
  qualify group labels with the source/tissue prefix. The same name
  resolving to the SAME groups+samples (several comparison entries sharing
  an anchor pair, e.g. `WT→CKO→TRA` and `WT→CKO→E2` both deriving
  `WT_vs_CKO`) is legal and derives ONCE (duplicates skipped) — never invent
  alias group names per entry to dodge a collision; aliases make every
  downstream consumer compute the identical contrast twice under two names.
  Wire keys are `<cname>.<dname>` so every comparison keeps its own key
  (set_locus_chain walks chains per comparison and needs the shared pair
  under each chain's keys); pseudobulk computes identical wire contrasts
  once (content cache) and writes each key's outputs, pseudobulk_go
  enrichment units reuse the canonical unit's outputs (unit_alias.tsv from
  the index checkpoint; GSEA only re-plots), and te_fraction drops
  identical duplicate columns — a shared anchor computes once end to end.
- The repo template `assests/test/design_example.json` ships `"_说明"` /
  `"_"`-prefixed comment keys — never copy them into a delivered design.
  The parser skips them but the user rejects them as fields not in the
  design spec; the JSON carries only scope → {groups, comparisons, tests}.
- "A vs B" phrasing lists a sample SET; its order is not reliably
  control-first. Enforce the control-first convention from biology and
  prior artifacts instead of copying the user's listing order.
- Validating through MetadataUtils stages fastqs first (`run()` symlinks
  and physically merges multi-lane files — GB-scale), then derives pairs.
  Use a throwaway outdir and stub `MetadataUtils._merge_files`; never
  point the validator at the project's real output dir.
- A scope key that does not equal the tissue attribute raises "samples
  belong to tissue X, not the scope key" — copy the meta's tissue values
  verbatim rather than normalizing case.
