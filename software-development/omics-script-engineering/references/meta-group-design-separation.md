# Meta grouping vs comparison design

## Rule
Keep `design` as the comparison role/tag (`ctr_X` / `exp_X`) and add a separate `group` column for biological grouping.

## Recommended semantics
- `group`: sample membership for group-based workflows (e.g. DESeq2, StringTie summaries)
- `design`: pairwise contrast encoding for workflows that need one-to-one comparison

## Parsing pattern
- Prefer `sample_info.group` when building `sample_groups`
- Fall back to the legacy `sample_id` prefix only when `group` is missing
- Preserve `design` unchanged for pair builders
- **Builder completeness (hard requirement)**: the map must cover EVERY
  sample column a downstream matrix will carry. A builder that derives
  groups from the contrast pairs only is wrong twice over: samples in no
  contrast get dropped (consumer crashes with "samples missing from
  groups"), and the keys become contrast-role names (splitting one
  biological group into role variants) instead of the `group` column
  values. Derive from `sample_info.group` over ALL samples; before
  wiring, assert every count-matrix column appears in the map.

## Why
This avoids overloading a single field for two different concepts and keeps pairwise workflows backward compatible while enabling group-aware workflows.

## Downstream consumption (groups source for modules/engines)
- The sample→group mapping for any group-based consumer comes from
  `config["sample_params"]["sample_groups"]` (group → [samples], already
  derived by node.py from the meta `group` column; runDR keeps it
  RNA-only). Never hand-write a groups TSV and never re-parse the meta —
  proposing either when this key exists is a correction trigger.
- Subworkflows pass it to module configs as a TOP-LEVEL `sample_groups`
  key (StringTie_config precedent); engines consume it config-native as
  JSON (`--group-samples '{"group": [samples]}'`, the te_modification
  shape) — dict→JSON→dict, no intermediate file format.
- Group key order = presentation order (heatmap/scatter column order),
  within-group order = the sample list order; an engine's file-form
  alternative (`-m` TSV, row order) stays for standalone runs.

## Helper-script rule
Scripts executed via `shell()` inside a conda environment should receive explicit CLI args; do not depend on `from snakemake import config` unless the script is actually run by Snakemake as a script/workflow context.
