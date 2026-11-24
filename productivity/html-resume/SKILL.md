---
name: html-resume
description: "Build HTML resumes exported to PDF via Chrome headless."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [resume, cv, html, css, pdf, chrome-headless, layout, typography]
---

# HTML Resume

Use when: building or editing HTML resumes/CVs, fixing resume typography,
syncing bilingual resumes, or adjusting resume spacing and font consistency.

Build A4 one-page resumes in HTML+CSS, exported to PDF via Chrome headless.

## References

- `references/css-techniques.md` — label justify, font scale, print media, spacing
- `references/content-patterns.md` — skills vs experience, summary, interests, education

## Quick CSS Checklist

1. Font scale: 3 tiers (10pt title / 9pt subtitle / 8pt body) + 8.5pt emphasis
2. Single `line-height` on body — no per-element overrides
3. No font-size changes in `@media print` (Chrome headless applies them)
4. Label justify: `text-align: justify` + `text-align-last: justify` + `::after` phantom line
5. English resumes: ~0.5pt smaller than Chinese equivalents

## Quick Content Checklist

1. Skills = capabilities, not project experiences
2. Summary = narrative arc (identity → competency chain → differentiator)
3. Interests = bare noun list, not sentences
4. Education = "Program Name（Degree Type）" format

## Multi-variant production (one source profile → N role-targeted resumes)

When asked for several role variants (e.g. 技术支持 / 生产制造 / 管培生), fork
from the user's existing finalized HTML resume — it is both the CSS template
and the **authoritative data source**. Reorder/reword per target role:

- 技术支持: lead with 排障、客户沟通、文档培训; keep product-knowledge framing
- 生产制造: lead with 质量体系、SOP、工艺基础; keep "服从倒班轮岗" wording
- 管培生: lead with 组织管理、跨部门协同; keep student-leader bullets full-length
- Same facts everywhere; only emphasis, ordering, and summary change.
- Every number (GPA, ranking, scores) must come from an on-disk finalized
  resume or transcript — if the source is gone, omit the number, never
  reconstruct it from memory.
- Layout: one folder per variant with its own `photo.jpg` copy (HTML refs
  are relative), `<NAME>_简历.html` + PDF per the user's naming convention.

## PDF export: don't trust a silent loop

`google-chrome --headless --print-to-pdf` in a bash `for` loop with stderr
suppressed can produce **zero PDFs and exit 0** (profile-lock contention with
a concurrently running Chrome shows up only as a crashpad lock error on
stderr). Per-file recipe that worked:

```bash
google-chrome --headless --disable-gpu --no-sandbox --no-pdf-header-footer \
  --print-to-pdf="$ABS_OUT.pdf" "file://$ABS_IN.html"   # absolute paths
```

- Never suppress stderr on the first run; the `bytes written` line is the
  only success signal.
- Immediately `stat` the PDF and `pdfinfo` it — do not batch-generate then
  check at the end.

## Verification without vision (fallback)

If screenshots/vision are unavailable, structural verification still catches
real defects: `pdfinfo file.pdf` → Pages must be **1** (A4 overflow intent);
`pdftotext file.pdf -` → count non-empty lines, assert key fields present
(name, schools, employer), and inspect the **tail lines** — a complete final
sentence means no bottom-edge truncation (56/61/66 non-empty lines and clean
tails were the pass signal for a 3-tier 8pt/9pt/10pt layout in the 2026-10
batch). When vision IS available, still eyeball one variant for overlap and
photo rendering.

## Content-fill on an existing one-pager（"内容有点少"）

User points at a finished PDF saying 内容有点少 = **add content**, still one
page. Measure → add → re-measure loop (scripts at the end of this section).

1. **Measure first**: `pymupdf` page count + `max(block y1)` = bottom slack in
   pt (2026-11 管培生版: 121pt ≈ 14% ≈ 11 lines), plus ink-coverage % as a
   before/after baseline. Slack ÷ line box tells you how many blocks fit.
2. **The template is fixed-height + `overflow:hidden`** (`body{height:297mm}`):
   overflow shows up as a **spilled page 2**, not a quiet clip. Re-run the
   generator and assert `page_count == 1` after every added block.
3. **Overflow recovery order — layout first, delete words last**:
   `line-height` (1.4→1.32 ≈ 15pt) → `.section-title` margins (6/3px→4/2px
   ≈ 14pt) → inline `margin-top:6px→4px` → item `margin-bottom` 4→3px →
   `body` padding (6/8mm→5/6mm) → trim **your own** newly added sentences →
   only then touch user-authored text. One knob per re-render.
4. **Two-column block height = taller column**; a summary you just lengthened
   can dominate and unbalance the pair (was 65pt taller in that session) —
   tightening your addition fixes overflow *and* column balance together.
5. **Pixel acceptance checks** (also the fallback when `vision_analyze` only
   returns "Image attached natively" with no description): page count == 1;
   zero dark pixels within 1mm of all four edges (= no clipping); last section's
   key strings present on page 1; bottom margin ≥ ~6mm; ink coverage higher
   than before (10.1%→12.1% = content +20%).
6. **Sibling variants are the copy source**: other role folders
   (`基本材料/<岗位>/`) hold user-approved wording (project intros, tech-stack
   lines, 竞赛课题 block) — reuse verbatim and only re-depth for the target
   role; user-set content rules (e.g. "don't cite the BER paper") apply to
   **every** variant. Generator: `基本材料/gen_resume.py <html> <pdf>`.
7. If you offer a multi-select of what to add and `clarify` comes back
   timed-out/empty, proceed with the option marked "(推荐)" and enumerate every
   added block + layout knob in the delivery report for challenge.

**Measure (before adding)** — slack in pt ÷ line box (8pt × line-height ≈ 11pt)
= how many blocks fit; ask the user which blocks to add before spending it:

```python
import pymupdf
d = pymupdf.open(PDF)
ys = [b[3] for b in d[0].get_text("blocks") if b[4].strip()]
print("pages:", d.page_count, "bottom slack:", d[0].rect.height - max(ys), "pt")
```

**Acceptance (also the no-vision fallback)** — run after every regeneration:

```python
from PIL import Image
import numpy as np, pymupdf
d = pymupdf.open(PDF); p = d[0]
a = np.asarray(p.get_pixmap(dpi=130).convert("L")); h, w = a.shape
dark, m = a < 190, int(130 / 25.4)          # 1mm edge band
print("pages", d.page_count, "ink%", round(dark.sum() / (h * w) * 100, 1))
print("edge px", dark[:m,:].sum(), dark[h-m:,:].sum(),
      dark[:,:m].sum(), dark[:,w-m:].sum())  # all 0 = no clipping
rows = np.where(dark.any(axis=1))[0]
print("bottom margin mm", round((h - rows.max()) / 5.12, 1))   # >= 6
full = "".join(pg.get_text() for pg in d)
assert all(k in full for k in KEYS)          # last section didn't fall to page 2
```
