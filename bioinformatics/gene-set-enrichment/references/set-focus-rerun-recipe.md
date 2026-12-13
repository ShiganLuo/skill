# Rerunning GSEA + set_focus for selected units (pseudobulk_go)

Trigger: the user asks to “做 set_focus / set locus” (focus figures) for
pathways found significant in a theme scan — produce pipeline figures for
selected (unit × gene-set) combos only, without touching finished outputs.

## 1. Map ORA terms to GMT set names

ORA tables are species-native (`Description` vocabulary, e.g. rhesus
`mcc#####`); set_focus `sets` are human-symbol GMT set names. The two
vocabularies never match by grep — map explicitly. Aging theme
(`aging_human.gmt`, 18 sets) mapping:

| ORA Description | GMT set |
|---|---|
| Cellular senescence / GO cellular senescence | `KEGG_CELLULAR_SENESCENCE` (GOBP_/REACTOME_ variants also exist) |
| Longevity regulating pathway | `KEGG_LONGEVITY_REGULATING` |
| Longevity regulating pathway - multiple species | `KEGG_LONGEVITY_REGULATING_MULTISPECIES` |
| telomere maintenance (via telomerase/lengthening) | `GOBP_TELOMERE_MAINTENANCE` |
| telomere organization / protein localization to telomere | `GOBP_TELOMERE_ORGANIZATION` |

Combos come from significant ORA hits only (padj<0.05, per cell type ×
direction); a theme with zero significant hits gets no figures unless the
user explicitly asks for the near-significant ones too. A KEGG/GO term
and its semantic neighbour in the GMT are different gene lists — the
drawn set's own reversal must pass the SKILL.md set-level screen before
it becomes a combo.

## 2. Run config

Nested layout only — `pseudobulk_go.smk` reads
`Params.function.pseudobulk_go.{go_kegg,gsea,set_focus}`; flat keys under
`pseudobulk_go` are silently ignored. `set_focus` reuses `gsea.gmt` and
`gsea.value_col` (single source; never set them under `set_focus`). Keep
`value_col` equal to the project's earlier GSEA runs when figures will be
compared side by side. Working config skeleton (luanchao macaque project):

```json
{
  "indir": "<project>/diff/pseudobulk",
  "outdir": "<project>",
  "logdir": "<project>/log",
  "ROOT_DIR": "<Omics repo>",
  "env": {"env_dir": "/data/16T/Database/env",
          "function": "/data/16T/Database/env/function/function.sif"},
  "Params": {"function": {"pseudobulk_go": {
    "modes": ["all", "gene", "te"],
    "go_kegg": {"species": "macaque"},
    "gsea": {"gmt": "/data/16T/Database/Reference/geneset/aging_human.gmt",
             "value_col": "log2FC", "formats": ["png", "pdf"], "dpi": 300},
    "set_focus": {"sets": ["KEGG_CELLULAR_SENESCENCE"], "legend": "Senescence",
                  "figures": ["ora_vs_gsea", "single_panel", "rank_aligned"],
                  "formats": ["png", "pdf"], "dpi": 300}
  }}}
}
```

Tables-only mode: `set_focus.figures: ["none"]` (engine `-F none`) emits
exactly `ora.tsv` + `data_es_curve.tsv` + `data_ranked_set_members.tsv`
and NO focus figures. Use it when the only wanted figure is the cross-cell
overview (`function_pseudobulk_cross_cell` consumes these tables) — a
plain set_focus run across many unit × set combos otherwise buries the
deliverable in focus-figure byproducts. In tables-only runs the targets
are the per-combo `ora.tsv` paths.

## 3. Targets and invocation

- One target file per combo, e.g.
  `<outdir>/function/go_kegg/<counter>/<mode>/<tissue>/<contrast>/<cell_type>/set_focus/<SET>/ora_vs_gsea.png`.
  The rule emits every configured figure × format at once; `GSEA/gsea.csv`
  is pulled in as the rule's input automatically — never hand-list GSEA
  targets, and never aim at `function_pseudobulk_go_done` (it expands to
  every discovered unit × set).
- Direct snakemake (the README's recommended path), cwd = the project
  outdir so `.snakemake` metadata and `log/cmd` receipts stay with the
  project:

```bash
snakemake -s <Omics>/modules/function/pseudobulk_go/pseudobulk_go.smk \
  --configfile <cfg>.json --cores 8 --resources mem_mb=200000 \
  --sdm=apptainer --apptainer-args "--bind /data/16T" \
  --rerun-trigger=mtime <targets...>
```

After editing an engine script (e.g. `ora_vs_gsea.py`), existing outputs
still look up-to-date under `--rerun-trigger=mtime` (code changes are not
a trigger). Re-render with `--forcerun=function_pseudobulk_set_focus`
(`=` form — bare `--forcerun <rule> <target>` swallows the target exactly
like `--rerun-trigger`) and keep a `force` mode in the shipped driver
script so the refresh is reproducible.

Fallback — direct engine per combo, three triggers: (a) sibling outputs of
a rule you must not rerun have MIXED staleness across units (some png
stale, some pdf missing), no single `formats` config dodges all of them
and the DAG drags that rule in; (b) the new set comes from a DIFFERENT
GMT than the unit's existing `GSEA/gsea.csv` — routing through the rule
reruns `function_pseudobulk_gsea` with the new gmt and OVERWRITES the
unit's existing gmt's gsea.csv (regeneration outside the requested
scope); (c) filling missing unit × set combos whose units already carry
the canonical `GSEA/gsea.csv` + up/down lists and every finished output
must stay byte-identical — the engine writes only the new
`set_focus/<set>/` dirs, zero regeneration risk. Skip snakemake and call the engine inside the module
SIF (README §1.4 sanctioned; command template mirrors the rule exactly),
which writes only the `set_focus/<set>/` dirs:

```bash
apptainer exec --bind /data/16T /data/16T/Database/env/function/function.sif \
  python <Omics>/modules/function/pseudobulk_go/bin/ora_vs_gsea.py \
  -i <contrast>_<unit>_DEG.csv -u up_genes.txt -d down_genes.txt \
  -g <gmt> -s <SET> -c GSEA/gsea.csv \
  --gene-col gene --value-col log2FC --legend-prefix <Legend> \
  -o <unit>/set_focus/<SET> --dpi 300 -f png -f pdf \
  -F ora_vs_gsea single_panel rank_aligned
```

Direct-call notes: `-c/--gsea-csv` is only read for the `ora_vs_gsea`
variant's NES annotation — when requesting just `rank_aligned` /
`single_panel`, any existing gsea.csv path satisfies the required arg
(pass the unit's canonical one for provenance; a set absent from it is
a logged warning, not an error). `--legend-prefix` is lowercased in the
ora_vs_gsea/single_panel legend entries ("Other <prefix> set genes");
the set_locus engine behind `rank_aligned` keeps the prefix as-is. Since
the set_locus rework, `rank_aligned` renders the three-layer set-locus
figure (metric + running ES + barcode, NES/padj annotation) via
`bin/set_locus_chain.py`, and chain figures follow with rule
`function_pseudobulk_set_locus_chain`.

Figure scope (answer directly, don't re-investigate): `ora_vs_gsea` /
`single_panel` / `rank_aligned` are SINGLE-contrast products — any two-group
contrast gets them per unit x set. Only the `set_locus_chain` merged figure
requires a comparison with >= 2 consecutive contrasts (`experimental[i] ==
control[i+1]`); a single-contrast comparison produces no chain figure
(`rank_aligned` covers it). Repo spec: modules/function/pseudobulk_go/README.md §1.2.

`ora_hit` in `data_ranked_set_members.tsv` is UP-LIST ONLY (engine:
`ranked["ora_hit"] = ranked[gene_col].isin(up) & ranked["in_set"]`), so
ORA-hit counts equal `ora_up_k` and exclude down-side threshold members
(e.g. Macrophage up_k=3 but down_k=4). When annotating cross-unit figures
with ORA-hit counts, label them up-side, or extend to both sides explicitly
and document the deviation from pipeline `ORA hits` wording.

## 4. Legend batching

`set_focus.legend` is one global param per invocation but renders per
figure (“{legend} genes in up-regulated list”). When combos span several
set families, group targets by the legend word and run one invocation per
group (e.g. Senescence / Longevity / Telomere); the config copies differ
only in `sets` + `legend`.

## 5. Guardrails and verification

- Dry-run (`-n`) every group first. `function_pseudobulk_go` job count MUST
  be 0 — any GO/KEGG job means finished outputs would regenerate; fix
  config/targets before the real run. Expected: gsea jobs = #distinct
  units, set_focus jobs = #combos.
- After the run, per combo dir: `ora_vs_gsea|single_panel|rank_aligned` ×
  formats + `ora.tsv` + `data_es_curve.tsv` + `data_ranked_set_members.tsv`
  (with `figures: ["none"]` exactly the three tables — any png/pdf in the
  combo dir means the mode did not take);
  per unit `GSEA/`: `gsea.csv`, `gsea.rnk`, `gsea.<fmt>`. Then extract the
  verdict table: `ora.tsv` focus-set rows (k/K + padj per direction) and
  the `gsea.csv` row (NES, pval, padj, ES, size, leadingEdge). Ship the
  verdict table at the contrast root, one row per unit
  (`set_focus_verdicts.tsv`) — cross-unit composite figures read it as
  their single stats source (`references/cross-cell-figure-schemes.md`).
- Interpretation rules are the SKILL.md ones: ORA-vs-GSEA divergence is a
  finding, direction wording names the experimental group explicitly,
  single-sample contrasts use padj to rank only.

Ship the runner + config JSON + summary script under the user-named output
dir's `scripts/` (reproducible-scripts-in-output), not only in scratch.
