# Image-format output wiring (the `formats` contract)

Wiring the repo's multi-format plot-output contract (modules.md 脚本撰写
规范 #9, subworkflow.md 「绘图模块的 formats 参数」) into a module, or
sweeping it across modules. Reference implementations — read before
editing: `modules/DESeq2/bin/te_subfamily_bar.py` (script layer, CLI +
function double layer), `modules/regionplot/regionplot.smk` (rule
three-piece), `modules/decoil/decoil.smk` (nested param sections each
with their own `formats`), `modules/fiberbrowser` (full module: smk +
json + schema + README). Format set is matplotlib's savefig full set
(`src/common/util/LogUtil.py` `PlotFormat`):
`png pdf svg ps eps tif tiff jpg jpeg pgf raw rgba`.

## Layer checklist — every layer lands in ONE change

1. **Script**: `VALID_FORMATS` tuple (the 12-format set) near the top;
   function parameter `image_formats: Optional[List[PlotFormat]] = None`
   (`None` → the default below); fail fast with a `ValueError` listing
   the valid set — never silently skip an unknown format; save loop
   `for fmt in image_formats: fig.savefig(f"{out_base}.{fmt}", ...)`
   where the base name carries NO extension. CLI: `--format` with
   `action="append"` (or the script's existing flag name — see
   compatibility below). dpi passes through uniformly; matplotlib
   ignores it for vector formats — never branch per format.
2. **Rule (.smk)**: parse-time normalize (a bare string becomes a
   one-element list), then three pieces: `output:` expanded per format,
   `params` forwarded, run block expanded into the CLI flags; the
   `<module>_result` rule expands over the same list. `output:` cannot
   be a function in snakemake — the expansion must be a module-level
   list comprehension over the config value.
3. **Config surfaces (four, same change)**: module `<tool>.json` +
   `<tool>.schema.json`, workflow `config/<W>.json` + `<W>.schema.json`
   (schema entry: type list). Nested param sections each carry their
   their OWN `formats` key, never hoisted to module top level; under the
   per-rule convention (module-house-rules「Parameters are per-rule」) the key
   ultimately hangs under each CONSUMING RULE
   (`Params.<module>.<rule_name>.formats`), never one module-wide list). The
   key name is `formats` everywhere — `image_formats` was unified away as a
   hard rename (no deprecation fallback). Config VALUES
   are plain lists; schema entries are the metadata DICT
   (`{type, default, description}`) — a batch script writing both in one
   pass mirrors the dict into the config and producer validators then
   reject the config at parse time. Assert the per-target shape after
   writing (walk every `formats` key: dict anywhere in `config/*.json` is
   a bug), and close with `SchemaValidator().load(schema).validate(data)`
   over the touched pairs, comparing failure counts to a `git worktree`
   baseline so pre-existing template warnings are not read as regressions.
4. **node.py**: register one outfile per format. Registered targets and
   produced files must match character-for-character or Snakemake
   silently skips/rebuilds.
5. **Consumers**: any rule consuming a producer figure by hardcoded
   filename (report modules embed upstream figures like
   `gsva_heatmap.png`) must resolve the variant the producer actually
   emits — raster-first (png > jpg/jpeg/tif/tiff > first configured)
   for PPTX/HTML embedding. A producer gaining formats silently breaks
   a consumer still naming the old single extension; grep consumers for
   each figure base before expanding its outputs.

## Defaults

Default `formats` = the extension the module emits TODAY (a module
shipping `.pdf` profiles defaults to `["pdf"]`). The rollout adds
capability with zero behavior change when unconfigured — do not
normalize defaults to `png` as a cleanup. `[]` = no figure; it absorbs
on/off booleans like `no_plot` (one knob, one switch).

## R scripts

ggsave infers the device from the filename extension; its device set is
`png pdf svg ps eps tif tiff jpg jpeg` — pgf/raw/rgba are
matplotlib-only and must fail fast ON THE R SIDE with the R-valid list
in the message, not crash inside ggsave. R argparse pitfall: NEVER
declare the repeatable flag as `add_argument("--format", action="append",
default = NULL)` — the R argparse code generator emits Python
`default=[None]`, so the parsed value always carries a spurious NA
(`c(NA, "png")` when given, `NA` when omitted) and any format validation
dies with `Unsupported image format(s): NA`. Omit the `default` kwarg
entirely: Python argparse's own None default parses correctly and the
script's `is.null()` fallback then works. Base-graphics scripts (a
`jpeg()`/`png()` device call) need a device-per-extension helper
(`switch(fmt, png = grDevices::png(...), pdf = ..., ...)`) — convert
mm-based sizing to inches for pdf/postscript devices. The script's
current extension stays its default, same as Python.

## Report modules (figures embedded in PPTX/HTML)

Embedded figures additionally get standalone exports:
`figures/<name>.<fmt>` per requested format (deterministic name per
figure — the plotting function's subject), plus `figures/manifest.tsv`
as the declared output listing what was written. A file manifest, not
a `directory()` output (banned) — and the right shape when figure sets
are conditional on input presence. Embedding keeps using one raster
  copy (the png variant, else a temp raster). At RUNTIME inside the
  report script, resolve each consumed figure with a self-contained
  `_pick_variant(base)` helper: probe `<stem>.<fmt>` raster-first
  (png/jpg/jpeg/tif/tiff, then the rest of the valid set) over files that
  EXIST, return the legacy hardcoded path when none exist (zero behavior
  change at defaults), and route vector-only resolved variants
  (svg/pdf/ps/eps/pgf) to the script's missing-figure caption degrade —
  never into `add_picture`, which cannot embed vector formats.

## Tool-forwarding modules (the tool draws the figure)

Probe the tool's REAL format set inside its SIF before wiring
(`apptainer exec /data/16T/Database/env/<mod>/<mod>.sif <tool> --help`)
— the valid set is the TOOL's, not matplotlib's. Validate at parse
time and name the accepted list in the error. A tool with no format
switch keeps its single output plus a README note stating the
limitation — never fake multi-format support at the config layer.

## Vendored code

Vendored house statistics scripts stay verbatim (callers loop formats
around them). Vendored tool internals (a tool's own R plotting) get at
most a minimal hook — e.g. an env var the vendored script reads with a
default preserving current behavior — or a documented limitation; do
not rewrite vendored pipelines.

## Flag-name compatibility

The tree carries both `--format` (append) and `--formats` shapes. When
a script already has a format flag, KEEP its name and extend its
choices/validation to the full set — rename churn breaks existing call
sites and receipt scripts for no gain. A smallest-diff judgment call
(library helper looping vs caller looping) is fine; state which you
chose in the module README or the change summary.

## Repo-wide sweep execution

For a rollout across many modules: write ONE shared pattern brief
(canonical snippet per layer + per-batch file lists + verification
commands) into scratch; fan out parallel workers over DISJOINT module
directories; reserve every shared file (node.py, config/, subworkflow/)
for a single integrator pass afterward — concurrent edits to shared
files conflict, and the batches' consumer notes exist only after they
finish. Workers report changed files, per-figure defaults, consumer
notes (cross-module figure inputs they could not fix from inside their
batch), and test evidence; the integrator applies the consumer wiring
from those notes.

Verification per batch (paste evidence, do not assert): first the repo
harness — `python3 run.py --test <workflow>` and
`python3 run_module.py --test <module>` per touched module (config parse
+ raw.json + dry-run, seconds; snakemake must be on PATH — the `smk`
conda env); then `python3 -m py_compile` on touched scripts; `Rscript -e 'parse(file=…)'`
on touched R (parse needs no packages); `python3 -m json.tool` on
touched JSON; one multi-format smoke render
(`--format png --format pdf --format svg`, assert the three files
exist); grep touched `output:` blocks for leftover hardcoded figure
extensions. A full-tree smk parse sweep is cheap insurance before
handoff: `snakemake -s <smk> --config <synthetic> --list-target-rules`
per changed .smk. Shipped config/*.json carry null
`Params.workflow.*`/genome placeholders, so subworkflow smk parse checks
need scratch-resolved config copies (placeholder shapes → defaults,
tiny reference FASTA/GTF — some modules stat references at parse time);
failures that reproduce on a `git worktree` of HEAD are pre-existing,
not yours.
