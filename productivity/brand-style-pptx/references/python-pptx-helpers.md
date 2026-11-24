# python-pptx helpers for branded decks (proven 2026-11)

Reusable helper set — copy into a build script and adapt palette constants.
Key trick: `set_font` writes BOTH `a:latin` and `a:ea` typefaces so Chinese
renders consistently (pitfall 1).

```python
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn

NAVY = RGBColor(0x00, 0x21, 0x52)      # example brand values — sample yours
RED  = RGBColor(0xC0, 0x00, 0x00)
GRAY = RGBColor(0x80, 0x80, 0x80)
DARK = RGBColor(0x33, 0x33, 0x33)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "微软雅黑"

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]


def set_font(run, size=13, bold=False, color=DARK, name=FONT):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = name
    rPr = run._r.get_or_add_rPr()
    ea = rPr.find(qn('a:ea'))
    if ea is None:
        ea = rPr.makeelement(qn('a:ea'), {})
        rPr.append(ea)
    ea.set('typeface', name)


def add_text(slide, x, y, w, h, lines, size=13, bold=False, color=DARK,
             align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=1.15, wrap=True):
    """lines: list of str or (text, size, bold, color) tuples."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = wrap
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, ln in enumerate(lines):
        txt, sz, bd, cl = ln if not isinstance(ln, str) else (ln, size, bold, color)
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = spacing
        r = p.add_run()
        r.text = txt
        set_font(r, sz, bd, cl)
    return tb


def add_shape(slide, shape_type, x, y, w, h, fill=None, line=None, line_w=1.0,
              adj=None):
    sp = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if adj is not None:
        try:
            sp.adjustments[0] = adj   # corner radius for ROUNDED_RECTANGLE
        except Exception:
            pass
    if fill is None:
        sp.fill.background()
    else:
        sp.fill.solid()
        sp.fill.fore_color.rgb = fill
    if line is None:
        sp.line.fill.background()
    else:
        sp.line.color.rgb = line
        sp.line.width = Pt(line_w)
    sp.shadow.inherit = False
    sp.text_frame.margin_left = sp.text_frame.margin_right = Inches(0.12)
    sp.text_frame.margin_top = sp.text_frame.margin_bottom = Inches(0.06)
    return sp


def shape_text(sp, lines, size=13, bold=False, color=DARK,
               align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.MIDDLE, spacing=1.1):
    tf = sp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for i, ln in enumerate(lines):
        txt, sz, bd, cl = ln if not isinstance(ln, str) else (ln, size, bold, color)
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = spacing
        r = p.add_run()
        r.text = txt
        set_font(r, sz, bd, cl)


def content_page(title, media_dir, title_color=NAVY):
    """Uniform content page: corner decoration, red rule, title, footer."""
    slide = prs.slides.add_slide(BLANK)
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = WHITE
    slide.shapes.add_picture(media_dir + "corner_strokes.png",
                             Inches(10.15), Inches(-0.25), width=Inches(3.55))
    add_shape(slide, MSO_SHAPE.RECTANGLE, 0.55, 0.42, 0.55, 0.05, fill=RED)
    add_text(slide, 0.52, 0.52, 10.2, 0.75, [(title, 24, True, title_color)])
    slide.shapes.add_picture(media_dir + "footer_slogan.png",
                             Inches(11.2), Inches(6.98), width=Inches(1.65))
    add_text(slide, 0.55, 7.0, 6.0, 0.32,
             [("deck footer text ｜ 汇报人：", 9, False, RGBColor(0x99, 0xA4, 0xB6))])
    return slide


def bullets(slide, x, y, w, h, items, size=13, gap=6, marker=True, color=DARK,
            marker_color=RED):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.line_spacing = 1.2
        p.space_after = Pt(gap)
        if marker:
            r0 = p.add_run()
            r0.text = "■ "
            set_font(r0, size - 3, True, marker_color)
        r = p.add_run()
        r.text = it
        set_font(r, size, False, color)
    return tb
```

## Chart snippet (brand-colored, CJK-safe)

```python
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

cands = ["Noto Sans CJK SC", "Source Han Sans SC", "WenQuanYi Micro Hei"]
avail = {f.name for f in font_manager.fontManager.ttflist}
plt.rcParams["font.family"] = next(c for c in cands if c in avail)
plt.rcParams["axes.unicode_minus"] = False
# bars: highlight argument-critical category in RED, rest in NAVY
```

## Verification loop (mandatory)

```bash
soffice --headless --convert-to pdf OUT.pptx --outdir /tmp/v
pdftoppm -png -r 60 /tmp/v/OUT.pdf /tmp/v/slide
# PIL contact sheets (2 cols) -> vision_analyze each sheet for
# overflow / truncation / overlap / tofu -> fix -> re-render
```
