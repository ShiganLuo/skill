---
name: scientific-report-ppt
description: Scientific report PPTs with python-pptx and matplotlib.
tags:
  - pptx
  - report
  - matplotlib
  - scientific
  - presentation
  - bioinformatics
triggers:
  - report PPT
  - analysis report
  - QC report
  - scientific presentation
  - data report slides
---

# Scientific Report PPT Generation

## When to Use

When the user asks for a **scientific report PPT** with figures, charts, and data from bioinformatics analyses. This is the established pattern in the Omics workflow project.

**Do NOT use the JSON spec approach** (pptx_create.py from the powerpoint skill) for scientific reports — it produces text-heavy, visually poor results. The user explicitly rejected this: "太没有内容,太卡通了" (too little content, too cartoonish), "毫无内容,还很丑" (no content, ugly).

## Critical: Look at Existing Report Modules First

Before creating any report PPT, **always check existing report modules** in the project:

```bash
find workflow/Omics/modules -type d -name "*report*"
```

Read their `bin/generate_report.py` to understand the established pattern:
- `workflow/Omics/modules/RNAseq_report/bin/generate_report.py`
- `workflow/Omics/modules/PeakCalling_report/bin/generate_report.py`
- `workflow/Omics/modules/ncRNAseq_report/bin/generate_report.py`

These modules use **direct python-pptx with matplotlib** — follow their exact pattern.

## Pattern Overview

1. **Generate figures with matplotlib** — create professional scientific plots
2. **Save to temp files** via TempImageStore
3. **Build slides** using helper functions (_header, _bullets, _table, _add_picture)
4. **Save PPT** — prs.save(output_path)
5. **Cleanup** temp images

## Key Design Principles

- **Every slide has a header bar** — dark navy (#0D1B2A), white text, 28pt bold
- **Every slide has figures or tables** — NOT just bullet points
- **Color scheme**: Navy + Accent (#00F5D4) + professional neutrals
- **Font sizes**: Header 28pt, body 13-14pt, table 10-11pt
- **Figure quality**: 300 DPI, tight layout, white background
- **No cartoon shapes** — use matplotlib for real scientific figures

## Helper Functions (from report modules)

See `references/helpers.md` for the complete helper function implementations:
- `_header(slide, text)` — navy header bar with white title
- `_textbox(slide, ...)` — styled text box
- `_bullets(slide, ...)` — bullet point list
- `_table(slide, ...)` — table with alternating row colors
- `_add_picture(slide, ...)` — image with aspect ratio preservation
- `TempImageStore` — manages temp figure files

## Workflow

```python
# 1. Create presentation
prs = Presentation()
prs.slide_width = Inches(13.333)  # 16:9
prs.slide_height = Inches(7.5)

# 2. Generate figures
img_store = TempImageStore()
fig, ax = plt.subplots(figsize=(12, 5))
# ... create plot ...
fig_path = img_store.save_fig(fig, "my_plot")

# 3. Build slide
slide = prs.slides.add_slide(prs.slide_layouts[6])  # blank layout
slide.background.fill.solid()
slide.background.fill.fore_color.rgb = C_BG
_header(slide, "My Analysis Results")
_add_picture(slide, fig_path, 0.5, 1.2, 12.3, 5)
_bullets(slide, 0.5, 6.3, 12.3, 1, ["Key finding 1", "Key finding 2"])

# 4. Save
prs.save("output.pptx")
img_store.cleanup()
```

## Verifying the Deck

Report generators embed figures via `_add_picture()`-style helpers that
silently skip anything they can't resolve — a path bug yields a text-only
deck and exit code 0. Always prove images landed after generating:

```bash
unzip -l output.pptx | grep -c ppt/media        # expect one per figure
```

A figure-heavy deck under ~100 KB has zero embedded images.

### Auditing image↔slide correspondence ("slide图片对不上")

When the user reports that slide images don't match, run
`scripts/audit_pptx.py DECK.pptx SOURCE_DIR...` (stdlib-only: extracts the
deck, maps slide→media via slide rels, byte-hashes embedded media against
source trees, flags aspect distortion >3% and overlapping shapes). Then
verify content in this order:

1. **File level (decisive)** — every embedded image should be byte-identical
   to a source figure whose path matches the slide's contrast/direction
   (e.g. `.../Young_2M_vs_Old_12M/TEcount/volcano/...` on the Young-vs-Old
   slide). Byte identity also proves the deck is not stale relative to
   regenerated figures.
2. **Content level** — `vision_analyze` the original embedded media (never a
   downscaled slide preview — small composites make vision invent
   plausible-but-wrong labels like sample names and counts) and ask for the
   plot's own title/legend/labels; compare against slide title and bullets.
   Counts quoted in slide text must match figure legends (volcano up/down n,
   intersection sizes, NES values).
3. **Numeric tables** — spot-check slide table rows against the source
   TSV/CSV the figures came from (top DE features, enrichment terms). This
   localizes which side is wrong when table and figure disagree.

Do step 1 plus the audit script first and give the verdict before
exhaustive visual passes — the user wants the answer promptly, not a replay
of the audit. Verify in the same container the pipeline uses to produce the
report (e.g. `apptainer exec --bind <data-root> report.sif python3 ...`): if
it can build the deck it can validate it. If no slide renderer (soffice)
exists anywhere, an HTML re-render of slide XML geometry is a last resort
for layout only.

## Fonts (user standard, applies to all report modules)

- Figure text (matplotlib): latin = Times New Roman, CJK = SimSun (宋体), via
  per-glyph fallback: `plt.rcParams["font.family"] = ["Times New Roman", "SimSun", ...CJK/DejaVu fallbacks]` (matplotlib >= 3.6). Always set
  `axes.unicode_minus = False`.
- PPTX text: per-run `a:latin typeface="Times New Roman"` + `a:ea typeface="宋体"`
  (python-pptx `font.name` sets latin only; add `a:ea` right after `a:latin` via
  lxml `addnext`). Apply deck-wide with an `apply_deck_fonts(prs)` helper called
  before `prs.save()`.
- Fonts live in /home/luosg/.local/share/fonts and are baked into the report SIF
  (/data/16T/Database/env/report/report.sif) at /usr/local/share/fonts/user.

## Pitfalls

- **User explicitly rejected** colored boxes/shapes as figure substitutes — always use matplotlib for real data
- **User explicitly rejected** text-only slides — every slide needs visual content
- **Must check existing report modules** before creating new report PPTs
- **JSON spec approach produces poor results** for scientific presentations
- **Do NOT put PPT files in source code repositories** — output to data directories only
- **User expects you to find real content** — search for figures, diagrams, and data online, don't just create placeholder shapes
- **Include ALL datasets** — if there are 4 groups (e.g., hystera CR, hystera scTE, ovaries CR, ovaries scTE), show ALL of them, not just one
- **Include marker gene lists** — users want to see the complete marker sets used for annotation
- **Don't distort images** — use aspect ratio preservation in `_add_picture()`; never stretch images to fill space
- **Workflow description should be generic** — filtering parameters vary by tissue and quantification method; don't hardcode one specific set of parameters
- **PPT must be comprehensive** — include: workflow, QC results, cell type proportions (all groups), marker lists, differential analysis, conclusions
- **Table formatting** — use alternating row colors, centered text, bold headers (see RNAseq_report pattern)
- **Images on disk but not in the deck?** Check the extension guard first: `os.path.splitext(path)[1]` keeps the dot (".png") while extension whitelists usually don't ("png", "jpg", ...) — the comparison rejects every file and `_add_picture` silently returns None. Normalize with `lstrip(".")`.
- **A slide is missing a figure that exists on disk** → the module built a different path than the producer wrote. Diff them: upstream pipelines reorganize output layouts (e.g. quant-method nesting `<contrast>/TEcount/PCA/...` vs expected `<contrast>/PCA/...`). Resolve with a probe helper that tries both layouts instead of hardcoding one.
- **Right source file, wrong chart type = generator fallback, not a mapping bug.** When byte-hashing proves the slide image IS its named source figure yet the content is a degraded or different chart (e.g. a single-bar "Intersection Size" chart where the title promises a Venn), grep the generator for `except ImportError` / fallback plot branches — a missing plotting lib makes it silently draw a substitute chart type. Slide titles are not evidence of intended content either: shared i18n label keys get reused across slide types and name the wrong chart family; trust the figure's own title/labels via `vision_analyze` on the embedded media.
- **Report modules copy shared helpers verbatim** — after finding a bug in one `*_report/bin/generate_report.py`, grep every sibling report module for the same pattern and fix them together; they were all copy-pasted from the same template.
- **After generating figures, check matplotlib `findfont` warnings** — a missing CJK font silently renders Chinese labels as tofu boxes in the embedded figures even though slide text is fine.
- **Table extents lie** — `<a:tr>` rows auto-grow at render to fit text, so a graphicFrame's declared `<a:ext>` is a creation-time minimum, not the rendered size. Budget ≥0.28 in per table row (10–11pt) when checking layout; a 14-row table declared at 2.5 in overflows the slide at render even though XML extents show no overlap.
- **graphicFrame transforms live in `p:xfrm`, not `a:xfrm`** — parsing slide XML with an `a:xfrm` lookup silently drops every table from geometry audits and HTML previews, producing misleading "no table on this slide" results. Check both namespaces (`el.find('.//a:xfrm') or el.find('.//p:xfrm')`).
- **Header bar vs title textbox overlap is by design** — `_header()` puts the title text over the navy bar; ignore that pair when triaging overlap reports from the audit script.
- **Regenerating one figure refreshes more than one file** — figure scripts emit one format per `--format` flag while deliverables keep twins (png + pdf) and result dirs get bundled (`results_pdf.zip`). Re-run with every delivered format, then rebuild the bundle and diff its listing against disk (`unzip -Z1 zip | sort` vs `find . -name '*.pdf' -printf '%P\n' | sort`) — the diff catches files that appeared after the last bundle. A zip that silently serves stale figures defeats the regeneration.
- **Never hardcode sample-to-group mappings or display names** — `infer_group()` and `_short_name()` must be configurable via JSON config (`sample_groups`, `short_names`) with CLI passthrough (`--sample-groups`, `--short-names` as JSON strings), falling back to auto-detection when not provided. Same for group color maps in plots — use a dynamic fallback palette instead of hardcoded `{"7SL": ..., "U1": ...}` dicts. See `ncRNAseq_report` module for the full pattern: JSON defaults → smk `config.get()` → `_json.dumps()` in cmd → `argparse` → module-level `_SAMPLE_GROUPS` / `_SHORT_NAMES` dicts populated in `main()`.
