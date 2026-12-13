#!/usr/bin/env python3
"""Audit a generated report PPTX for image<->slide correspondence.

Usage: audit_pptx.py DECK.pptx [SOURCE_DIR ...]

Reports per slide: embedded media -> byte-identical source file(s), placed
aspect ratio vs pixel aspect ratio (distortion flag >3%), and overlapping
shapes (ignore the header-bar/title pair by design). Stdlib only.
"""
import hashlib
import os
import re
import struct
import sys
import tempfile
import zipfile
from xml.etree import ElementTree as ET

NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
}
R_EMBED = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"
EMU = 914400


def sha16(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:16]


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(32)
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", head[16:24])
    return None


def jpg_size(path):
    with open(path, "rb") as f:
        data = f.read()
    i = 2
    while i < len(data) - 9:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2, 0xC3):
            h, w = struct.unpack(">HH", data[i + 5 : i + 9])
            return (w, h)
        if marker == 0xD8 or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        length = struct.unpack(">H", data[i + 2 : i + 4])[0]
        i += 2 + length
    return None


def media_px_size(path):
    return png_size(path) or jpg_size(path)


def slide_shapes(slide_xml, img_map):
    """Yield (kind, label, x, y, w, h) in slide order; tables come from p:xfrm."""
    root = ET.fromstring(slide_xml)
    sp_tree = root.find(".//p:cSld/p:spTree", NS)
    if sp_tree is None:
        return
    for el in sp_tree:
        tag = el.tag.split("}")[1]
        if tag not in ("sp", "pic", "graphicFrame"):
            continue
        xfrm = el.find(".//a:xfrm", NS) or el.find(".//p:xfrm", NS)
        if xfrm is None:
            continue
        off = xfrm.find("a:off", NS)
        ext = xfrm.find("a:ext", NS)
        if off is None or ext is None:
            continue
        x, y = int(off.get("x")) / EMU, int(off.get("y")) / EMU
        w, h = int(ext.get("cx")) / EMU, int(ext.get("cy")) / EMU
        label = tag
        if tag == "pic":
            blip = el.find(".//a:blip", NS)
            fname = img_map.get(blip.get(R_EMBED)) if blip is not None else None
            label = "IMG %s" % fname
        elif tag == "graphicFrame":
            rows = len(el.findall(".//a:tbl/a:tr", NS))
            label = "TABLE (%d rows, ext is render minimum)" % rows
        else:
            t = el.find(".//a:t", NS)
            label = "text %r" % ((t.text or "")[:30] if t is not None else "")
        yield tag, label, x, y, w, h


def collect_sources(roots):
    out = {}
    for root in roots:
        for dirpath, _dirs, files in os.walk(root):
            for fn in files:
                if fn.lower().endswith((".png", ".jpg", ".jpeg")):
                    p = os.path.join(dirpath, fn)
                    try:
                        out.setdefault(sha16(p), []).append(p)
                    except OSError:
                        pass
    return out


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    deck = sys.argv[1]
    roots = sys.argv[2:]
    src_by_hash = collect_sources(roots) if roots else {}

    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(deck) as z:
            z.extractall(tmp)
        slides_dir = os.path.join(tmp, "ppt", "slides")
        media_dir = os.path.join(tmp, "ppt", "media")
        names = [f for f in os.listdir(slides_dir) if f.endswith(".xml")]
        names.sort(key=lambda s: int(re.search(r"\d+", s).group()))

        for sf in names:
            slide_xml = open(os.path.join(slides_dir, sf), encoding="utf-8").read()
            rels_path = os.path.join(slides_dir, "_rels", sf + ".rels")
            rels = open(rels_path, encoding="utf-8").read()
            img_map = dict(
                re.findall(r'Id="(rId\d+)"[^>]*Target="\.\./media/([^"]+)"', rels)
            )
            print("---", sf)
            shapes = list(slide_shapes(slide_xml, img_map))
            for tag, label, x, y, w, h in shapes:
                if tag == "pic":
                    fname = label.split(" ", 1)[1]
                    mp = os.path.join(media_dir, fname)
                    digest = sha16(mp)
                    matches = src_by_hash.get(digest, []) if src_by_hash else []
                    px = media_px_size(mp)
                    note = ""
                    if px:
                        src_ar = px[0] / px[1]
                        plc_ar = w / h if h else 0
                        if plc_ar and abs(src_ar - plc_ar) / src_ar > 0.03:
                            note = "  <-- DISTORTED"
                    shown = matches if matches else ("NO SOURCE MATCH" if roots else "")
                    print(
                        "   %s  %.2fx%.2f in  %s%s"
                        % (label, w, h, shown, note)
                    )
                else:
                    print("   %s  @%.2f,%.2f %.2fx%.2f in" % (label, x, y, w, h))
            for i, (_k1, l1, x1, y1, w1, h1) in enumerate(shapes):
                for (_k2, l2, x2, y2, w2, h2) in shapes[i + 1 :]:
                    ox = min(x1 + w1, x2 + w2) - max(x1, x2)
                    oy = min(y1 + h1, y2 + h2) - max(y1, y2)
                    if ox > 0.05 and oy > 0.05:
                        if "text" in (l1, l2) and ("TABLE" in l1 or "TABLE" in l2):
                            hint = " (table auto-grows at render; re-measure)"
                        else:
                            hint = ""
                        print(
                            "   OVERLAP %.2fx%.2f in: [%s] vs [%s]%s"
                            % (ox, oy, l1, l2, hint)
                        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
