# 报告/图件/PPT 交付

Trigger: updating generated reports/decks/figures, slide surgery.

- R argparse engines (repo R scripts): never pair `action='append'` with
  `default = NULL` — argparse's Python codegen emits `default=[None]`, so
  the first `--format png` parses as `c(NA, "png")` and the option
  validator dies far from the cause. Omit the `default` clause entirely;
  the append action then starts from a clean list.

- A label-only or metadata-only correction to a DELIVERED artifact (rename
  a cluster annotation, fix an obs column) is a POST-PROCESSING rule over
  the finished artifact, never a config knob threaded into the producing
  rule: the knob forces a full re-run of the expensive producer for a
  minutes-scale edit, and a producer that renumbers ids across its
  iterations (scanpy_auto re-clusters leiden) lets an id-keyed override
  land on a different population after the rerun. For the in-place
  overwrite this user prefers (parallel artifact stems like
  `<name>_reannotated.h5ad` beside `<name>.h5ad` read as clutter): the
  correcting rule's declared output is a MARKER file next to the artifact
  (`<artifact>.reannotated`), the script backs the artifact up to `.bak`
  (one generation, repo convention) and atomically replaces it, and every
  downstream consumer adds the marker as a CONDITIONAL input
  (`lambda wc: [marker] if gate(wc) else []`) so it can never read a
  pre-correction artifact — snakemake's one-producer-per-file rule
  forbids declaring the overwritten path itself. node.py registers the
  marker only under the config gate that enables the correction. When the
  fix overwrites deliverables IN PLACE, first give the exact file-level
  overwrite/preserve list (which files the pass rewrites, which stay
  byte-identical, where the backup lands) — the user gates execution on
  that accounting before approving. And verify every promised
  regeneration against the actual files (mtimes/contents of the new
  plots or reports), not against code comments: a default that exists
  only in a docstring but not the code leaves stale artifacts while the
  report claims they were rebuilt — the user WILL look at the images.

- run.py CLI arg order: `--counters` is `nargs+` and swallows EVERYTHING
  up to the next option-looking token — `--counters scTE cellranger
  --sdm apptainer` parses `apptainer` as a counter name and dies with
  `Unsupported counter`. Place `--sdm`/`--log` before `--counters`, or
  terminate the counters list with `--` when appending trailing options.
  SAME trap in raw snakemake: `--forcerun` is `nargs+`, so
  `--forcerun scanpy_reannotate /path/to/target` swallows the target path
  into the forcerun list and the run silently falls back to the default
  target `rule all` (the whole outfile set enters the DAG). Put explicit
  file targets BEFORE `--forcerun`, or use `--forcerun=<rule>`.

- run_module mode quirks when launching or checking on a live run: it launches snakemake
  with cwd=ROOT_DIR, so the snakemake log lands in the REPO root's
  `.snakemake/log/`, not the module outdir (the outdir's `.snakemake/log/`
  holds only older direct-snakemake runs and will read as stale "done");
  and it generates the wrapper `<outdir>/.run_module/all.smk` (rule all +
  expand targets) only in default no-`--target` mode — with `--target <rule>`
  it runs the module smk directly and no wrapper appears; and with `--snakefile` an explicit `--config` is IGNORED
  entirely — the module template json materializes over the effective
  config path (its `effective config` log line, typically
  `<outdir>/<stem>.config.json`) and the template's values win wholesale
  (a hand-built config still yields `root: null` in the effective JSON), so
  for custom configs invoke snakemake with `--configfile` directly; and
  modules whose rules carry no sample wildcards need `--target <rule>` or
  run_module aborts with "No output patterns generated".

- Updating a GENERATED report or deck (PPTX/HTML): edit the generator and regenerate, never hand-edit the artifact; full rules (md5-verify embedded content, per-slide artifact COUNTS, stale-layer disambiguation, one-flag-per-invocation deck CLIs) in `references/generated-deck-editing.md`.

- Rebuilding figures from a REFERENCE figure set (deck/paper/report the user names as the model): export every reference figure and `vision_analyze` each one BEFORE rebuilding — titles/slide text mislead about what is plotted, and a substituted chart type reads as an evasive placeholder. Replicate chart type and annotation semantics exactly; slide-mapping and ambiguous-metric rules in `references/generated-deck-editing.md`.

- Porting an ad-hoc figure script into a module: first verify the
  DELIVERED figure actually realizes its source README's claims —
  recompute every documented annotation from the data and vision-count the
  labels drawn in the delivered PNG. Annotation loops keyed to the wrong
  subset (e.g. matched against one group only) render NOTHING while the
  README documents the labels; surface any documented-vs-rendered gap and
  get the user's口径 decision before choosing which behavior the port
  encodes. Regression-anchor the port at delivered-figure fidelity
  (derived tables byte-identical; figures vision-equal or the diff source
  named).

- Structural slide surgery (remove + add slides) via python-pptx can corrupt the package (sldIdLst-only removal → duplicate zip part names on the next add_slide): prefer in-place slide rebuilds, `.bak` first. Full deck/report/figure-editing rules in `references/generated-deck-editing.md`.
