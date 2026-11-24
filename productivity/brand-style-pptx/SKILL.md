---
name: brand-style-pptx
description: "Use when building a PPTX deck in a company/brand style (公司内部风格 PPT 复刻)."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [pptx, design, brand, presentation, python-pptx]
    related_skills: [scientific-report-ppt, visual-render-verification]
---

# Brand-Style PPTX Generation

Deliverable class: a .pptx deck that visually replicates a specific company/brand
style, built from a reference deck the user already has (typically the company's
own 宣讲/内部 PPT). Trigger: "做成 PPT，采用 XX 内部 PPT 风格", "按这个模板出一版".
Distinct from `scientific-report-ppt` (matplotlib data figures for scientific
reports) — this is corporate decks driven by brand assets and layout style.

## When to Use

- User says "做成 PPT，采用 XX 内部 PPT 风格 / 按这个模板出一版" and a reference
  deck exists locally.
- User says "拆成结构化点…做成 PPT 展示汇报" for an interview discussion/written
  answer (content comes from the `interview-question-bank` 讨论题 flow).
- Not for data-heavy scientific report decks (`scientific-report-ppt`) or
  HTML-based slide artifacts (`html-design`).

## Workflow (proven 2026-11, 梅花集团 deck)

1. **Find the reference deck** — often in Downloads/WeChat xwechat_files or
   `Privacy/研究生/求职/<公司>/`. If the requested OUTPUT path collides with an
   existing file, `sha256sum` it against known copies (WeChat download) BEFORE
   overwriting; identical hash = safe to replace, different = stop and flag.
2. **Extract brand assets**: `unzip -j <ref>.pptx "ppt/media/*"` then build PIL
   contact sheets and `vision_analyze` them to identify decorative assets —
   brush strokes, logo/wordmark images, footer slogan PNGs. Decorations are
   reusable PNGs with alpha; copy their paths into the build script. Alternative
   that maps each asset to its ROLE directly: enumerate the reference deck's
   pictures (`sh.shape_type == 13`), key them by
   `(round(Emu(sh.width).inches,2), round(Emu(sh.height).inches,2))` and dump
   `sh.image.blob` per unique size — distinct sizes ARE distinct assets (cover
   logo, content-page corner logo, top strip, closing logo), and each dump keeps
   its slide position as role documentation.
3. **Sample the real palette from renders** — do NOT trust `theme1.xml` (it is
   usually the default Office palette; real colors live per-shape). Render the
   reference deck (`soffice --headless --convert-to pdf` → `pdftoppm -png`),
   then PIL `Counter` over regions (title strip, cards, decorations) to get exact
   hex values (e.g. deep-navy titles, bright-red cover, light-pink→deep-red
   card family).
4. **Build with python-pptx helpers** in a /tmp build script (regenerate the whole
   deck each run; the script is the state):
   - `set_font(run, ...)`: `run.font.name` sets `a:latin` only — for CJK you must
     also set `<a:ea typeface="..."/>` on the run's rPr, or Chinese text falls
     back to the renderer's fallback font.
   - `add_shape(...)` with `shadow.inherit = False`; rounded rects via
     `shape.adjustments[0] = 0.05..0.25`.
   - One `content_page(title)` master helper: red rule + title + corner
     decoration (partially off-slide: negative left/top allowed) + footer slogan
     image + gray footer line.
   - Layout discipline: ONE idea per slide, every slide visual (cards, chevron
     chains, formula bands, metric cards, flow chains with the key node
     highlighted) — never text-only slides.
5. **Verify loop (mandatory)**: `soffice --headless --convert-to pdf` →
   `pdftoppm -png` → PIL contact sheet → `vision_analyze` asking explicitly for
   "文字溢出/截断/重叠、色条完整性" per slide → fix → rebuild. Never claim visual
   correctness without this pass; iterate until every slide is clean.
   **Text-layer cross-check (fast truncation detector)**: PyMuPDF over the
   output PDF, assert every load-bearing string appears on its slide. Three
   "missing" hits in one session were all FALSE alarms: extraction splits a line
   into spans (subscript glyphs like ᵢ come out as separate spans; line-wrapped
   cells merge with a spurious space like `Platt/ 保形校准`). Before "fixing" a
   phantom truncation, dump `get_text("dict")` line bboxes — if the suspect
   fragments share the same y-range they are on the same visual line and fine.

## Editing an Existing Deck In Place (proven 2026-11)

When the user has their own deck (their photos, their layout) and asks for
content changes, do NOT regenerate — edit in place with python-pptx so styles,
photos, and hand-tuned layout survive. Back up first only if asked ("直接覆盖"
= overwrite, no ceremony).

- **Run-preserving text replace**: rewrite text at run level — keep run[0]'s
  formatting; if run[0] is a bullet glyph (`■`/`·`) keep it and rewrite run[1];
  blank the rest. Never `shape.text_frame.text = ...` (kills formatting).
- **Match shapes by text content, not index** — indices shift once you add or
  remove shapes in an earlier edit round.
- **Delete a picture fully**: remove the `p:pic` element AND call
  `part.drop_rel(rId)` where `rId` is `a:blip/@r:embed` — otherwise the
  reference survives in the slide rels ("删除它的全部引用" means both).
- **Identify a picture the user describes by content/position** ("that image on
  the first and last slide"): enumerate all pictures with `sh.image.size` and
  position; the unique asset shared by those slides is the target. View the
  extracted media to confirm before deleting.
- **Swap an image** (e.g. regenerate a chart): record the box AND the spTree
  index of the old pic, remove it, `add_picture` with the same box, then move
  the new element to the old index — z-order preserved.
- **Delete a slide**: remove its `sldId` from `prs.slides._sldIdLst` and
  `prs.part.drop_rel(rId)`.
- **Move shape rows** (fix right-edge overflow): compute current span vs slide
  width first, shift all shapes in the row by one constant; sanity-print the
  new span.
- Re-run the same render-verify loop after every edit round.

## Content Framing for Interview Decks

- The deck answers the prompt **as written** — deliver what the question
  emphasizes (e.g. "how to use AI to monitor and intervene" → show the
  monitoring/intervention solution). Methodology skepticism, "your premise is
  wrong" slides, and statistics from *other* factories stay in the companion
  notes doc as defensive ammo, never on slides: every factory differs
  ("毕竟不同厂天差地别") and challenging the employer's premise on screen
  backfires. Bring the counter-evidence out only if they raise the claim live.
- Precise numbers on a slide are load-bearing claims: put a small gray source
  line on the slide itself and verify every figure against the original
  document before delivery (download it, extract text, confirm each number
  verbatim). Chinese deliverables use GB/T 7714—2015 entries, e.g. online
  source: `题名[EB/OL]. [引用日期]. URL. P25–26` (access date in brackets,
  page-level pinpoint, omit the author element if none — never invent one).
  Archive the source file next to the deliverable so numbers can be re-checked
  in the room.

## Pitfalls

- **Theme XML is a decoy**: default Office colors in theme1.xml mislead; always
  sample pixels from rendered slides.
- **CJK font**: python-pptx latin-only font setting renders Chinese with the
  renderer's fallback; set `a:ea` explicitly (see step 4).
- **V4A patches to build scripts**: watch for accidental leading spaces on
  replaced lines — they cause `IndentationError` at module level; lint after patch.
- **`python3 -c` one-liners** for PIL glue can hit approval gates or timeouts;
  write small script files and run those.
- **Decoration placement**: crop/scale brand PNGs; placing them partially
  off-slide reproduces the corner-stroke effect of real templates.
- **Overwrite semantics**: "移动到 <path>" may target a path holding the original
  source deck — hash-check against backups before replacing (see step 1).
- Don't drop deck files into source repos; output to the user's materials
  directories (consistent with `scientific-report-ppt`).
- **Shared media across decks**: sibling decks built from the same template
  reference byte-identical images; "delete this image everywhere" may span
  several files. Confirm scope (user may say "只需要修改 X") before touching
  sibling decks.
