# IGV/UCSC rendering — feed files to `modules/track/bin/track.py`, never re-implement

`track.py` is the shared renderer:

- `--mode ucsc` takes a plain list of track files (bigwig/bed/bedgraph) and writes UCSC track lines.
- `--mode igv` takes a config JSON (reference fasta/index/cytobandURL, GTF tracks, publicPathMap, js path) plus track files and renders the interactive HTML.

To browse a new result type, generate a config JSON and call track.py — never write a new igv.js page. The `igv` config section lives in the workflow config (see `config/PacVar.json` for the full key set: `js` / `id` / `publicPathMap` / `fastaURL` / `indexURL` / `cytobandURL` / `tracks`).

## Type detection pitfall

Fixed in `_track_type`: non-bedgraph suffixes used to be declared `type=bigWig` in ucsc track lines. `.bed` / `.bed.gz` now map to `type=bed`. Verify the emitted `track type=` line when feeding a new file format to ucsc mode.

## Relative `bigDataUrl` in ucsc track lines

UCSC track lines use RELATIVE `bigDataUrl` paths — the track file is only meaningful relative to the directory layout it was generated in.

## decoil ecDNA application (structure / plot / compare / igv / ucsc rules)

The decoil visualization integration (rule shapes, bin scripts, sif bind-mount quirks, the decoil_structure.py circular gene-model conventions) is tracked in the **user-owned** `decoil-visualization` skill — needs `hermes curator adopt decoil-visualization` before autonomous edits can land there. When working on decoil viz rules:

- `decoil_plot` (per sample): summary.txt + reconstruct.ecDNA.filtered.bed → size-distribution log-histogram + topology composition + ecDNA region table. `bin/decoil_plot.py` with `--mode single|compare`.
- `decoil_structure` (per sample): **check eccDNA detection before drawing**. Empty filtered BED (header-only) throws `pd.errors.EmptyDataError` — must be caught → output a "No ecDNA detected" placeholder. When detected, draw a circular structure per `circ_id`. `bin/decoil_structure.py`, `Params.decoil.structure.{formats,max_per_fig}`; over `max_per_fig` (default 12) auto-pages to `.pN.<fmt>`. decoil 2.0.2 itself has no plotting subcommand (upstream commented out) — structure plots must be hand-drawn.
- Structure plots MUST include gene-function annotation (user requirement — a pure-coordinate circle has no value). 4 layers outer→inner: gene-name labels (oncogenes purple + bold; genes split by the circle get `*` suffix on the name) → gene bars (red = intact full containment, orange = truncated where a breakpoint falls inside the gene body — a gene is truncated iff its region is not fully contained in a single fragment) → fragment main ring (colored by chromosome) → dose ring (inner orange, `--bw` coverage bigwig, per-bin coverage normalized to 1x = whole-genome mean via `load_bw_mean_coverage`, log-capped at 100x — **must use the fixed WGS mean baseline; normalizing to the per-ring max makes every ring look full**). Center hub shows `N genes / N oncogene / N truncated`. Companion output `decoil_structure_genes.tsv` (gene / status / onco / region / median_coverage / tpm — tpm column reserved for expression coupling via `--tpm`).
- Rule passes `--gtf` from `config.genome.gtf` and `--bw` from `bw_dir`; `outfiles` must register BOTH png + genes.tsv.
- Ring-style gene-model conventions (iterated to convergence — read `decoil_structure.py` current state before editing): **match `modules/sv/bin/utils/gene_model.py` drawing conventions**. Introns = dashed arcs between exons (drawn only in exon gaps, NOT across the whole gene), width `INTRON_W=0.006` (much thinner than `EXON_W=0.075`), radius exactly centered `r_lane - EXON_W/2`. Strand direction: **no arrows / triangles / tapers** (user explicitly rejected) — fixed-size arrow arcs ≈ 7° dwarf short genes (<400 bp); taper was tried and rejected (still a disguised arrow + introduces a cross-0kb angle-reversal bug). Exons = solid full-height blocks, **per-gene unique color** (hash-based hue + linear probe to avoid collisions; cache by gene name since `gene_color` is called twice — model + label). UTR = exon overlaid with gene-color alpha=0.35 + white stroke 0.3. **No CDS layer** (DNA diagram, not transcript model — user explicitly rejected). `//` junction-break marker: draw only when the gene-span end falls within ±2 bp of a fragment clip boundary OR the gene extends past a fragment end (visible end = fragment boundary) — the old "unconditional slash at both ends" mislabeled singly-cut genes as doubly truncated.
- All taper / angle-split math must first normalize arc angles to the same branch (`e1n < e2n → +360`) and cap taper length to the exon's own arc width, or matplotlib's Wedge `theta1 > theta2` wraps a full 360° band.
- Legend: gene-structure elements (exon / intron / UTR / junction break) all black `#1A1A1A`; coverage stays gold. Legend sits in a dedicated blank strip on the right (x ≈ 1.38), canvas xlim extended to 1.80. `figsize` aspect MUST match the data-range aspect (xlim span 3.35 / ylim span 2.85 → figsize 9.4 × 8.0), otherwise `aspect equal` squeezes the ring into a corner and labels scatter.
- Gene-name labels: **pinned to the gene start angle, never slide along the arc** — short genes pin at 5′ start; long genes (>90° arc) anchor at arc midpoint. Collision resolved by **radial stacking**: each occupant records (angle, ring); tick labels at ring=0; a new label only bumps up a ring when it collides with a same-ring occupant within 20° (each ring is 0.10R, starting at R+0.14, outside tick labels at R+0.055). Also treat a collision when angle-diff <5° across adjacent rings (rotated-text width projects radially and squashes the neighbouring layer).
- Tick spacing auto-adapts to ring length: pick the first step from (5, 10, 20, 25, 50, 100, …, 5000) that yields ≤ 12 major ticks around the ring; minor ticks 5:1 unlabelled. Fixed 10/50 kb spacing labels-overlap on large rings.
- Micro exons (< 100 bp) are 1–3 px on a ~150 kb ring — the white stroke fills the block and looks like a white bar. Resolution limit, not a bug.
- **Micro genes (total arc < 0.15°) get forced partitioned rendering** (user-settled): moved out of the gene lane — dot drawn in a dedicated narrow band between the hub white circle (r = 0.40) and the innermost gene lane (r ≈ 0.46); name drawn in a dedicated band outside the tick ring (R + 0.10 + ring × 0.09). Micro-gene dot / micro-gene name / large-gene model occupy mutually exclusive radii — never squashed at any angle.
- **zorder trap**: the hub is a white Circle drawn last (zorder=6) — same-zorder earlier elements get hidden entirely. If an element "is in the code but not on the plot", check zorder + late-drawn white patches first. Use a matplotlib spy (monkeypatch `Axes.plot` to record data + transData pixel coords) — don't guess by re-rendering.
- **No leader lines for labels** (user ruled this a design mistake). When name↔model correspondence is unclear, fix visibility and attribution of the element itself — do not add lines crossing the coverage ring.
- Read the existing draw logic before editing. Delete stale comments describing old behaviour (they mislead subsequent edits) — don't layer patches under wrong comments.
- **Fragment join: no dedicated tick** — coverage-ring white gaps + truncated-gene `//` already express it doubly. The third marker (coral tick) is redundant; user explicitly removed it.
- After edits, run render verification + visual magnified check. During iteration use a synthetic fixture (small BED + hand-written GTF snippet containing one intact gene, one truncated gene with internal exon, one edge-touching UTR) via `apptainer exec` for second-level turnaround, then real data for count reconciliation.
- Ring-layout lessons (wrap-around-aware greedy, radial stacking, SAT collision after `set_xlim`, rotated-text AABB over-estimate requires inverse projection for true length, clip exon/gene body to fragment range to avoid giant arcs, double-slash break for long introns, micro-gene forced partitioned dots instead of omission) are detailed in the `decoil-visualization` skill. Linear layouts are naturally immune to these geometry pitfalls.
- `np.clip` pitfall: `of max or min must be given` — always use the function form `np.clip(arr, min, None)`.
- **Output shape (user-settled): one ecDNA = one standalone large figure** — `--one-file-per-cycle` generates `<prefix>_circ<id>.<fmt>` (8×8 in square, PPT-page friendly), `Params.decoil.structure.one_file_per_cycle` default true. The summary grid `decoil_structure.png` MUST still be generated (Snakemake `MissingOutputException` otherwise). Per-cycle output dir must `makedirs` first or `FileNotFoundError`.

GTF feature-layer loading: `load_gtf_all_features(path)` does a **single pass** returning genes / exons / utrs DataFrames together (4 passes on a large GTF 5.8 s → single pass 3.1 s; **no CDS load** — user explicitly rejected). Generic interface `load_gtf_features(path, feature_type)` accepts `str` or `tuple` for the second arg. gffutils is a NEGATIVE optimization here: 1.51 M-line GTF build = 145 s (1.45 GB `.db`) + 9.8 s queries, vs 3.1 s single-pass parse. Only worth it for "one library + many incremental interval queries"; not for full reload per call. decoil.sif lacks gffutils — top-level `import gffutils` raises `ModuleNotFoundError`. Must be a try/except optional import (`create_db` is never called in decoil_structure). Container invocation: `apptainer exec --bind /data/pub:/data/pub /data/pub/<USER>/Database/env/decoil/decoil.sif python <script>` + full CLI args (sample / ecdna-bed / summary / gtf / bw / o / max-per-fig / one-file-per-cycle / `-f png`).

decoil output semantics (verified from source):

- `summary.txt`: `label=ecDNA` is **pure size** — `size > 0.1 Mb` (`ECDNA_MINSIZE`), independent of complexity.
- `reconstruct.ecDNA.filtered.bed` = `label=ecDNA` AND `score ≥ FILTER_SCORE` (source default 0, project config sets 5 — so when summary has an ecDNA row but the filtered BED misses the circle, check `filter_score` first).
- `graph.gpickle` = pickled MultiGraph fragment-assembly graph (intermediate, debugging).
- `reconstruct.json` = most complete result (score / conf / topology details); summary and bed are both derived from it.
- `reconstruct.links*.txt` = intra-circle fragment first↔last joins (consumed by ring visualization tools).
- `reconstruct*.fasta` = circle sequences.
- `score` (estimated_proportions) ≈ circle abundance.
- Structure-plot data chain = `summary.txt` (ecDNA rows) ⇔ `reconstruct.ecDNA.filtered.bed` — reconcile `circ_id` between the two before plotting.

Other decoil rules:

- `decoil_compare` (aggregate): cross-sample counts / size overlay / topology stacking + shared / unique region table (key = full `chr:start-end` coordinate string, never abbreviated).
- `decoil_igv` (per sample): generates the config track.py igv mode needs (`decoil_igv_config.py`) + calls `track.py --mode igv` → interactive HTML; locus default = largest ecDNA region.
- `decoil_ucsc` (per sample): `track.py --mode ucsc` writes UCSC track-line file (coverage bigwig + ecDNA BED) → `visualization/ucsc_track.txt`.
- decoil.sif has matplotlib + pandas, but `apptainer exec` MUST pass `--bind /data/pub:/data/pub` or module paths are invisible.
- After rendering, visually check for label overlap / truncation / garbled text, reconcile counts against `summary.txt`, then report.
- Settled display form: one ecDNA = one standalone large figure (`--one-file-per-cycle`, 8×8 in square, `<prefix>_circ<id>.<fmt>`). Multi-circle aggregate grids are hostile to dense labels; prefer per-cycle large figures, grid only as the rule's required summary. Note: the summary png is still a declared rule output and must exist even in per-cycle mode; `makedirs` before writing.
- ecDNA fragment merge: BED `groupby (sample_id, circ_id)` taking `min(start)` / `max(end)`; a 1 bp start difference across samples makes the shared table call them unique — that's coordinate variance, not a bug.
