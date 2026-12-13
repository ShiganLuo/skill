---
name: gene-set-enrichment
description: Use when running ORA/GSEA enrichment or set_focus figures.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [bioinformatics, gsea, ora, enrichment, fgsea, figures]
    related_skills: [figure-labels, scientific-figures, omics-pipeline-design, thesis-results-writing]
---

# Gene-set enrichment (ORA / GSEA)

Run, verify, and plot gene-set enrichment on Omics pseudobulk DEG outputs.
GO/KEGG ORA comes from the pipeline; GSEA numbers must come from fgsea in
the pipeline's exact convention, and the figure must carry the verdict.

## Inputs and provenance (Omics repo)

- DEG table: `modules/scanpy` rule `scanpy_pseudobulk` (pydeseq2) at
  `diff/pseudobulk/<tissue>/<counter>/deg_pseudobulk_gene/deg_<tissue>/<contrast>/<cell_type>/`.
  `log2FC` = treat vs ref = experimental vs control (positive = up in the
  experimental group). Confirm direction from the design JSON
  (`control_group_name`/`experimental_group_name`) before writing any
  "up in X" claim.
- up/down gene lists and ORA tables (`up_genes.txt`, `kegg_up.csv`, ...):
  `modules/function/pseudobulk_go` (script `modules/function/bin/go-kegg.r`);
  ORA thresholds are rule params (lfc_cut=1, p_cut=0.05).
- Gene sets are DATA-DRIVEN since the GO/KEGG redesign: the tested-set
  roster comes from the unit's four GO/KEGG ORA tables (`go_{up,down}.csv`,
  `kegg_{up,down}.csv`, rows with padj < 0.05), harvested per comparison
  into `function/go_kegg/sig_sets.tsv` by checkpoint
  `function_pseudobulk_sig_sets` (engine `bin/discover_sig_sets.py`);
  set membership comes from the per-unit `go_kegg_sets.gmt` (four-table
  terms × full GO/KEGG annotation members) exported by `go-kegg.r`.
  Custom GMTs under `/data/16T/Database/Reference/geneset/*.gmt` are
  legacy inputs. ORA statistics downstream are EXTRACTED from the four
  tables (single source of truth), never recomputed as a second
  hypergeometric.
- ORA-vs-GSEA focus figures are produced by the pipeline, not hand-run
  scripts: rule `function_pseudobulk_set_focus` (tables: `ora.tsv` +
  data tables, engine `bin/ora_vs_gsea.py` extracting ORA from the four
  tables) + rule `function_pseudobulk_set_focus_fig` (figures only,
  `--skip-tables`). Set list = the sig_sets roster (comparison-level
  union of ORA-significant terms); figures render only for units the
  roster marks significant (sig_cells column — 不显著不出图), config
  carries only `set_focus.legend`/`figures`/`formats`/`dpi`. The plot
  ranking column (`--value-col`) must equal `gsea.value_col` —
  the same key drives fgsea and the drawn ES curve. Rerunning GSEA +
  set_focus for selected unit × set combos (config JSON, target files,
  legend batching, dry-run guardrail): `references/set-focus-rerun-recipe.md`.
  Figure-type gating: `ora_vs_gsea` / `single_panel` / `rank_aligned` are
  per SINGLE contrast — any two-group contrast qualifies. Only
  `set_locus_chain` / `set_locus_concordance` need >= 2 consecutive
  contrasts of one comparison (`experimental[i] == control[i+1]`); a
  single-contrast comparison produces no chain figure and `rank_aligned`
  is its designated single-contrast equivalent (gating spec:
  `modules/function/pseudobulk_go/README.md` §1.2).

**Pathway-universe choice (answer from the right table).** "Which
pathways change / are ORA significant" is answered from the species-
native GO/KEGG ORA tables (`go_{up,down}.csv`, `kegg_{up,down}.csv`) —
the broad universe. The GMT is only the GSEA-tested set collection (its
padj is BH across the tested sets). The three-stat
  figure family (NES + GSEA padj + ORA padj) now runs on GO/KEGG terms
  directly: `go-kegg.r` exports `go_kegg_sets.gmt` (four-table terms ×
  full annotation membership) and `gsea.r` runs fgsea over that whole
  universe (padj = BH across it) and annotates `ora_up/down_padj` (+ k/K)
  onto `gsea.csv`; cite ORA padj from those columns or the four tables,
  never from a recomputed hypergeometric.

## Ad-hoc ORA on selected gene sets (outside the pipeline)

Peak/hotspot-proximal gene sets need a custom-universe ORA and a module
inventory first (the repo has enrichment engines with fixed backgrounds
and input formats): procedure, gene2go offline recipe, term filters in
`references/ora-custom-universe.md`. Standing rules: universe = genes
eligible for selection (not genome/OrgDb default), query set = exactly the
drawn figure's gene set, ≥ 2 query genes per reported term, reference DB
must be fully downloaded before parsing.

## GSEA: match gsea.r convention exactly (procedure)

1. Rank: gene symbol, average log2FC over duplicate symbols, sort descending.
2. Call fgsea exactly as `modules/function/bin/gsea.r` does:
   `fgsea(pathways, stats, minSize = 15, maxSize = 500, nPermSimple = 10000)`
   after pre-filtering pathways by overlap size 15..500.
3. Run the WHOLE gene-set collection, never one set: `padj` is BH across
   tested sets, so a single-set run only yields unadjusted numbers.
4. Extract the target row: NES, pval, padj, ES, leadingEdge.
5. R env (check `conda env list` first; an env named `gsea` may exist):
   `conda create -n gsea -c conda-forge -c bioconda r-base=4.3 bioconductor-fgsea=1.28.0 r-data.table`
   — the bioconda channel is required; the local pkgs cache alone cannot
   build this env.

**Pitfall — ranking convention flips the verdict.** Any re-implementation
or sanity permutation must use the same ranking metric AND weighting as
fgsea (log2FC rank, |log2FC|^1). Ranking the same data by Wald statistic
instead turned p≈0.31 (n.s.) into p≈0.0003 — never report a GSEA
significance claim from a re-implementation until it reproduces fgsea's
ES to 3 decimals in fgsea's own convention.

**Pitfall — BH direction in re-implemented ORA/padj scans.** BH adjusted
p is computed BACKWARD over the p-sorted list (`adj_i = min(p_i·n/i,
adj_{i+1})`); a forward running-min caps every value at the smallest
adjusted p and makes all sets look equally significant. Before trusting
any batch ORA/padj scan written outside the pipeline engine, reproduce
the engine's own table row-by-row (k, K, pvalue, padj to <1e-9) — a scan
whose per-set padjs are suspiciously identical across very different set
sizes has a broken correction.

**Pitfall — GO set membership is the annotation CLOSURE, not the direct
annotation.** Exporting GO members via a direct-annotation keytype
(`keytype = "GO"`) silently truncates sets (a term with 247 closure
members exports 2) and every downstream symptom is "0 hits in the ranked
list" or vanishing GSEA rows; ORA/GSEA semantics use the transitive
annotation closure (GOALL-based membership in `org.*.eg.db` terms), so
verify the exported member-count distribution against closure sizes
(GO p50 ~50–200, not single digits) before trusting any enrichment run.

**Pitfall — csv/tsv.** `data.table::fwrite` writes comma-separated by
  default even under a `.tsv` name; pass `sep = "\t"` or the Python reader
  finds no `pathway` column.

**Pitfall — set naming must be deterministic ACROSS units.** GO and KEGG
  share some descriptions ("T cell receptor signaling pathway" = one GO +
  one KEGG term). A per-unit "suffix `(ID)` only on collision" rule names
  the same term differently in units where only one of the pair appears,
  and every name-keyed lookup (roster → gmt → ora/gsea rows) then fails in
  the other units; colliding names also collapse into one path token.
  Canonical rule: decide the ` (ID)` suffix from a census of the FULL
  GO+KEGG annotation (suffix iff the cleaned description maps to >1 term
  ID globally), keep path tokens carrying the suffix (unique), resolve
  engine-side as exact name → path-form → suffix-stripped (unique hit
  only), and compare table rows through a suffix-stripped key. Never merge
  per-unit names by length or file order.

**Pitfall — rerun scope.** When re-running module rules to add new targets,
always pass `--rerun-trigger mtime` and dry-run first: a params mismatch
against the original run's config otherwise silently regenerates finished
outputs (GO/KEGG tables and figures) alongside the new work.

- **Container binds + flag quirk (batch rerun).** Running the module via
  `snakemake --sdm=apptainer` on this host auto-binds only the snakemake
  source-cache; data paths are invisible inside the SIF and every rule
  fails with exit 1. Always pass `--apptainer-args "--bind /data/16T"`
  (and write `--sdm=apptainer` as one token — `--sdm apptainer <target>`
  swallows the target into the flag's choices).
- **`--rerun-trigger` is `nargs='+'`**: `--rerun-trigger mtime <target>`
  swallows the first target as a trigger choice; use the `=` form
  `--rerun-trigger=mtime` before positional targets.
- **Stale-output dodge without touching/regenerating**: when some declared
  output of a rule you must NOT rerun is older than its input (e.g. a png
  left behind by a later pdf-only engine rerun), align the config's
  `formats` to the fresh format so the stale file leaves the declared
  output list — dry-run (`-n`) must then show 0 jobs for that rule before
  the real run.

## Verification before a thesis figure

- The ES drawn in the figure (same ranking/weighting as fgsea) must equal
  fgsea's ES to 3 decimals.
- Cross-check the significance verdict with a second method
  (fgseaSimple with explicit nperm, plus an independent permutation in
  the same convention) before asserting significant / not significant.
- The ES panel must never clip the running curve: its ylim has to cover
  the `data_es_curve.tsv` min/max (check numerically — stray curve
  fragments hugging a panel edge mean a clamped ylim). Place the
  `NES = …` annotation on the side away from the curve's maximum as plain
  text in verified whitespace — a background box behind annotations is
  rejected (figure-labels), so side-select against the curve's peak
  quarters instead.

## Figure rules (standing user preferences)

- GSEA panels follow the gsea.r / gseapy reference style — element
  checklist in `references/gsea-figure-style.md`.
- The figure carries its verdict in-figure: annotate
  `NES = …, padj = …` on the ES panel (values from the real fgsea run).
  An ES curve alone reads as "enriched" regardless of the caption.
- No individual gene-name labels on the GSEA stack itself (user
  decision); but the companion volcano/ORA panel MUST name-label the
  significantly DE set members (ORA hits) — the user expects those
  labels there. Use a collision-free label ladder in a right-side
  gutter with short leader lines (see plot_ora_vs_gsea.py), and verify
  no label overlaps/clipping programmatically.
- Statistic terminology is uniformly `padj` (axis `-log10(padj)`, annotation `padj = …`) per figure-labels. Figures show padj ONLY — never print raw `pval` beside it; padj is the convincing quantity and a mixed p-quantity display gets challenged.
- **Trim redundant encodings.** Every element must carry information the data shape does not already show: direction end-labels (Positive/Negative) follow the DATA's orientation and flip sides when the enrichment side flips, not a fixed left/right convention; legend entries never restate group definitions already readable from the figure (a `(A: …, B: …)` parenthetical gets flagged as redundant); baseline/zero reference lines the eye can infer are dropped (a `log2FC = 0` vline on a rank-locus figure reads as clutter).
- Axis-side orientation notes (positive/negative) are BLACK plain text at
  the left/right ends matching the rank direction (positive left,
  negative right — the ranking is descending) — never in the legend's
  red/blue encoding colors, which readers take as group membership; wrap
  long group names to a second line instead of shrinking the font.
- The running-ES panel carries no gene rug: when a barcode layer locates
  set members below, a second position encoding in the ES panel is
  redundant.
- Figure text uses full biological state names (ovariectomy, ovarian
  transplantation, middle age), never state abbreviations; statistical
  terms (NES, padj, log2FC) stay abbreviated.
- House spec for these figures: no in-figure titles/footnotes, one
  figure-level legend, missing values never drawn, pval_adj=0 shown as a
  finite lower bound above all real points; after drawing, programmatically
  check label collisions and edge clipping.

## Rescue narratives: chain set-locus figures (module rule)

Intervention→rescue designs (ovariectomy → ovarian transplantation) need
the SAME gene set's set-locus figure (rank metric + running ES + barcode
per contrast) from every consecutive contrast of one design comparison,
stacked vertically in ONE image. The merge
key: same cell type + same set, both panels on a shared RANK-FRACTION
axis (rank/N, 0–1) — absolute ranks differ between contrasts and cannot
be aligned; the fraction axis makes the barcode-mass flip between panel
ends read as the rescue signal. Label only the reversal core (set
members significant in both contrasts with opposite sign) via gutter
ladders in both panels; annotate each panel's ORA focus row for the
pattern-relevant direction; gate
delivery on the engine's text check (`overlaps=none outside=none`).
Implementation is the module, not ad-hoc scripts: engine
`modules/function/pseudobulk_go/bin/set_locus_chain.py` (`--figures
set_locus|concordance`; panel tags and side notes derive from design
group names — never hand-typed), rules
`function_pseudobulk_set_locus_chain_index` (raw chain discovery) →
`function_pseudobulk_set_locus_policy` (ORA gate + method selection from
real stats) → `function_pseudobulk_set_locus_chain` /
`function_pseudobulk_set_locus_concordance`, config
`Params.function.pseudobulk_go.set_focus.chain` + `chain_max_labels`.
Standard output home is the pipeline tree
`.../set_locus_chain/<comparison>/<cell_type>/<set>/set_locus_chain.<fmt>`
+ `set_locus_concordance.<fmt>` — hand-rendered copies in a rescue dir
vanish on rerun; if the user wants the figures "按标准产出", run the rules
against absolute output targets, not the engine ad hoc.

Method selection (discovery-time, from real ora.tsv/gsea.csv stats):
only ORA-significant rows output (the set's hypergeometric padj < 0.05
in EVERY contrast of the chain; skipped rows keep a `reason` in
`set_locus_chains.tsv` for audit). Chains >= 3 contrasts, or GSEA
significant in every contrast, get the set_locus chain figure; everything
else (2-contrast chain with GSEA n.s.) gets the concordance figure — a
single coordinate system with x = contrast-A log2FC, y = contrast-B
log2FC per gene, marginal density panels per axis, anti-diagonal
quadrants = direction flip, hit provenance by marker shape (circle = A
only, triangle = B only, star = both), and ORA-only annotations (no GSEA
text on an ORA-only figure). Stale standalone engines
(`merge_set_locus_rescue.py`, `single_panel_chain_pilot.py`) survive only
as deprecation stubs in output trees — do not extend them.

Procedure (screen first, draw second):
1. Discover rescued terms from the EXISTING per-contrast GO/KEGG ORA
   tables (no recompute) — perturbation side significant in one direction
   AND rescue side significant in the opposite direction.
2. **Validate the drawn set, not the term.** A KEGG/GO term and its
   semantic neighbour in a GMT are different gene lists: re-run the
   two-end hypergeometric on the exact GMT set to be drawn (fast, no
   container; background = the unit's ranked gene universe). Draw only
   sets whose own reversal passes (both ends p < 0.05 preferred) —
   term-level significance does NOT transfer to the drawn set.
3. Compute per-unit focus data (`ora_vs_gsea.py`) and fgsea NES (over the
   FULL gmt — padj is BH across the tested collection) only for the sets
   that passed step 2.
4. Draw with `set_locus_chain.py`; label only the reversal core (set
   members significant in both contrasts with opposite sign) via gutter
   ladders in both panels. Ship figures per cell type
   (`<rescue_dir>/<cell_type>/<SET>.png`), the screen + runner scripts
   under `<rescue_dir>/scripts/`. Stat tables ship WITH the figures:
   each figure dir carries `<SET>.gsea.tsv` (the fgsea full tables of
   both contrasts stacked with a `contrast` column) so every NES/padj
   cited on a figure is traceable in its own result directory — stat
   tables left only in deep per-unit dirs get challenged as "no file
   record".

**Pitfall — bimodal sets break direction auto-inference.** A set
significant in BOTH directions in the perturbation contrast (common for
large sets) makes the dominant-side inference pick the wrong reversal
pair; pass the explicit pattern (`--pattern A_up_B_down` /
`A_down_B_up`) chosen from the step-2 screen, never from one panel's
smaller padj.

**Pitfall — chain figures vs their single-contrast components.** Before
offering or refusing a figure type, verify the gating in
`modules/function/pseudobulk_go/README.md` §1.2 and look for precedent
output dirs in the target tree: `ora_vs_gsea`/`single_panel`/
`rank_aligned` run per single contrast, only the chain/concordance
figures need consecutive contrasts. "This figure only works for X
designs" claims are usually this conflation — settle it from the spec,
not from either party's recollection.

Pitfall — collision checks over `annotate` leaders: the Annotation
`get_window_extent()` override includes the leader arrow (a false
all-labels-overlap graph); call the base class
`matplotlib.text.Text.get_window_extent(t, rend)` for the check — full
rule in visual-render-verification.

## Interpreting ORA vs GSEA disagreement

ORA asks "is the set over-represented among thresholded up/down genes";
GSEA asks "does the whole set skew toward one end of the ranking". ORA significant + GSEA n.s. is coherent when a minority of set members pass
the DEG threshold while the rest scatter mid-ranking (show this with the
hit barcode / leading edge). Report both as answers to different
questions, not as a contradiction. The concordance chain figure is the
standard figure for exactly this case — and when a figure is FOR an
ORA-only pathway, its annotations spell out "over-representation (ORA)"
and carry no GSEA line at all.

Gene-set rules (GSEA, set_focus, chain figures) run on gene-level units
only: a TE-level DEG table's identifiers never match a gene GMT (zero
overlap — the enrichment is always empty), and the legacy `all` mode
(genes+TE mixed rows) is unnecessary alongside `gene`. Both are ILLEGAL
values of `pseudobulk_go.modes`, rejected by the schema enum (the .smk
never validates); the module default is the legal universe (`gene`).
The exclusion lives on the OUTPUT side (targets functions filter by
mode); input-function branches that block a rule are a spec violation
(outputs decide flow).

## Engine error policy: degrade at data boundaries, fail fast at config

The user requires zero recurring pipeline errors ("不希望天天看见报错").
Data-boundary conditions must WARN and produce a degraded but valid
output (a zero-hit set draws a flat zero ES curve and still delivers its
ORA rows; a set missing from the gmt warns and renders without
membership; oversized legends shrink then clip with a warning). Fail
fast ONLY for config/CLI/schema violations and true layout impossibility
— those should die early and loud. Classify every raise in an engine
into these two buckets before shipping it.

## Task-count mechanism

Job counts per rule, the upstream multiplication chain, and the LaTeX
formulas live in `modules/function/pseudobulk_go/README.md` §1.6 — cite
that section when asked "why so many jobs" instead of re-deriving.

## Cross-unit composite figures (one set across units)

"同一个基因集在不同细胞的表现" gets a composite figure SET with one
shared cell order — scheme menu (per-unit stats overview / member-log2FC
heatmap / rank-fraction small multiples / member-log2FC violin /
evidence matrix / ORA×GSEA synthesis), data sources, the
contrast-level verdict TSV, gating default and pitfalls:
`references/cross-cell-figure-schemes.md`. Offer the menu and
draw only after the user picks — figure schemes are a reviewed
delivеrable, not something to start building unprompted. Standing
content requirement: every drawn unit prints its key statistics (NES,
GSEA padj, ORA padj, n.s. included; a lean single-figure deliverable may
encode one of them instead of printing it, on explicit user
instruction), the set integrates ORA with GSEA in one joint view, not
only side by side, and rows with nothing significant are gated out of
the figure (kept in the TSV with a drawn flag). Two standing answers: (1) a row-gated figure showing 1–2
cells per set is NOT evidence that few cells change — the gate shows
threshold significance, not extent; answer "是不是真的只有这么少的细胞"
with the breadth table (cells by direction, e.g. NES>0 / NES>1 counts,
plus the 0.05–0.25 padj band per set) before any gate change, and never
loosen the gate unprompted; (2) unit discovery serves every unit in the
DEG tree, including hand-built subcluster units — the normal pipeline
never creates those, so their rows in a composite trace to manual DEG
work, and a carved-out subcluster is ADDITIVE to its parent
(double-counted) whenever both rows appear.

When the user narrows the set to ONE figure (typically the stats
overview), it becomes a PIPELINE product, not a kept script suite:
`modules/function/pseudobulk_go` rule `function_pseudobulk_cross_cell`
(engine `bin/cross_cell_overview.py`), one figure per
(contrast × set), inputs = per-unit `GSEA/gsea.csv` +
`set_focus/<set>/ora.tsv` (never recomputed), gene mode only, output
`<contrast>/cross_cell/{set}/cross_cell_NES_overview.{fmt}` + same-name
TSV (drawn flag keeps gated-out rows), config
`Params.function.pseudobulk_go.cross_cell.{formats,dpi,row_gate,sig}`.
This figure is the NON-CHAIN counterpart of `set_locus_chain`: single-
contrast comparisons get it, chain comparisons keep their chain figure —
and the split is ENFORCED in the pipeline, not manual bookkeeping: the
index engine (`bin/discover_cross_cell.py --designs`, fed
`root/<tissue>/<counter>/compare_design.json`) drops every contrast of a
chain comparison (>= 2 consecutive contrasts, same
`experimental[i] == control[i+1]` walk as `discover_chains.chain_of`),
so chain rows never leak into cross_cell output. The rule is registered
in `function_pseudobulk_go_done` / `_result` and scheduled by node.py
(gene mode only). Per (contrast x set), the checkpoint index
`cross_cell_index.tsv` decides the product: figure when >= 1 unit passes
  the row gate, else NO product at all — the index row (reason +
  per-cell stats) is the only record of the skip (skipped-marker files
  were removed by design); trust the index row, not directory
  listings, when asked what exists. Before generating new contrasts, prove the
engine reproduces the user-reviewed figure BYTE-IDENTICALLY at the
matched dpi (differing dpi only changes pixel size, not semantics —
compare at the reviewed figure's dpi); ship only the chosen figure's
code, the other schemes' code is deleted on the user's instruction, not
archived.

## Claim discipline: evidence vs absence (standing rules)

- **Non-significant / untested results carry no verdict.** Keep four row
  states distinct — significant change, tested n.s. (padj >= 0.05), not
  tested (padj n.a. after independent filtering), not detected (absent
  from the feature matrix). Only the first supports "changed"; the others
  are written "未获显著证据 / 检验效能不足 / 未检出", never "不变 / 无变化 /
  没丢". Reading n.s. as "no change" is the same falsification as drawing
  a missing value at a substitute position.
- **Burden of proof sits on the positive claim.** A phenotype statement
  ("细胞衰老发生", "通路被激活") needs positive evidence for each defining
  feature (senescence = stable arrest + markers + SASP, etc.). When a
  defining feature is unmeasured or unpowered, the verdict is
  "不足以认定" — never "证明未发生"; absence of evidence is not evidence of
  absence in either direction.
- **Check the detection floor before citing any fold change.** baseMean is
  the mean normalized count across every sample in the comparison; a
  log2FC computed from near-floor counts (a few counts per pseudobulk
  library) is a noise ratio and supports no claim either way. Two-group
  designs decompose exactly when the DEG table is unshrunken Wald output
  (verify `stat == log2FC / lfcSE`): mean_A =
  `2·baseMean/(1+2^log2FC)`, mean_B = `2^log2FC·mean_A`.
- **Decompose mixed-biology sets to marker level.** A set spanning
  opposing processes (KEGG cellular senescence mixes arrest effectors with
  proliferation genes) can shift on either arm's back; name the phenotype
  only after identifying which arm carries the signal, and prefer a
  contrasting module (e.g. quiescence vs senescence score) to separate
  look-alike states.
