#!/usr/bin/env python3
"""Scaffold: Fiber-seq locus browser plot (paper-figure style).

Copy and modify. The data layer below is lifted from a VERIFIED renderer;
the plot function is a trimmed skeleton — extend it per
`references/fiberseq-figure-semantics.md` (track order, colors, tiers).

CLI shape to keep (user preference: extras opt-in, default OFF):
  --locus "chr:start-end|Name"  --sam "Label=file.sam" (repeatable)
  --out PREFIX  --max-fibers N  --zoom  --dpi N  --format png,pdf
"""
from __future__ import annotations

import argparse
import math
import re
from pathlib import Path
from typing import List, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

# ---- palette (sampled from the source figure's pixels) ----------------
NUC_LINE = "#1A1A1A"      # nucleosomes = black line between blocks
LINKER = "#7D64AF"        # L = purple rectangles
FIRE_ORANGE = "#FAA555"   # 0.05 < q <= 0.10
FIRE_HI = "#E11919"       # 0.01 < q <= 0.05
FIRE_DKRED = "#7D3219"    # q <= 0.01 (RE/P)
COV_NUC, COV_MSP, COV_FIRE = "#C0C0C0", "#9370B8", "#E04040"
M5C = "#A0522D"
LABEL_BOX = "#E4F0DC"
HILITE, HILITE_EC = "#C9E4F2", "#7FB3D0"

CIGAR_RE = re.compile(r"(\d+)([MIDNSHP=X])")


# ---- SAM parsing ------------------------------------------------------
def parse_ma(val: str):
    """Ma:Z -> (nuc, msp, fire) read-space 0-based half-open intervals."""
    nuc, msp, fire = [], [], []
    for section in val.split("?"):
        if not section:
            continue
        body = section.split(":", 1)[1] if ":" in section else ""
        nums = [int(x) for x in re.findall(r"\d+", body)]
        recs = [(s - 1, s - 1 + l) for s, l in zip(nums[::2], nums[1::2])]
        if section.startswith("nuc"):
            nuc.extend(recs)
        elif section.startswith("msp"):
            msp.extend(recs)
        elif section.startswith("fire"):
            fire.extend(recs)
    return nuc, msp, fire


def read_sam(path: str, chrom: str, start: int, end: int) -> List[dict]:
    """Primary records (flag & 0x900 excluded) overlapping the locus."""
    fibers = []
    with open(path) as fh:
        for line in fh:
            if line.startswith("@"):
                continue
            f = line.rstrip("\n").split("\t")
            flag, rname, pos = int(f[1]), f[2], int(f[3]) - 1  # 0-based
            if flag & 0x900 or f[5] == "*":
                continue
            tags = {}
            for t in f[11:]:
                k, _ty, v = t.split(":", 2)
                tags[k] = v
            segs = aligned_segs(pos, f[5])
            ref_end = segs[-1][1] if segs else pos
            if rname != chrom or ref_end <= start or pos >= end:
                continue
            nuc, msp, fire = parse_ma(tags.get("Ma", ""))
            aq = [int(v) for v in tags.get("Aq", "").split(",")] if "Aq" in tags else []
            qs = [1.0 - v / 255.0 for v in aq][:len(fire)]  # fire-only sidecar
            fire_q = [(a, b, qs[i] if i < len(qs) else None)
                      for i, (a, b) in enumerate(fire)]
            fibers.append(dict(pos=pos, cigar=f[5], segs=segs,
                               nuc=clip_blocks_to_segs(nuc, segs),
                               msp=clip_blocks_to_segs(msp, segs),
                               fire_q=[(a, b, q) for a, b, q in
                                       [(max(a, s0), min(b, s1), q)
                                        for a, b, q in fire_q
                                        for s0, s1 in segs
                                        if s0 < b and s1 > a]]))
    return fibers


# ---- coordinate helpers ----------------------------------------------
def aligned_segs(pos: int, cigar: str) -> List[Tuple[int, int]]:
    """Reference intervals covered by M/=/X — deletions are gaps."""
    segs, ref = [], pos
    for n, op in CIGAR_RE.findall(cigar):
        n = int(n)
        if op in "M=X":
            segs.append((ref, ref + n))
        if op in "MDN=X":
            ref += n
    return segs


def clip_blocks_to_segs(blocks, segs):
    """Clip feature blocks to aligned segments — NEVER let a block bridge
    a deletion (phantom signal over zero-coverage gaps)."""
    out = []
    for a, b in blocks:
        for sa, sb in segs:
            lo, hi = max(a, sa), min(b, sb)
            if hi > lo:
                out.append((lo, hi))
    return out


def split_msp_by_fire(msp, fire_q):
    """MSP -> (linker intervals, fire intervals w/ q)."""
    linkers, fires = [], []
    for a, b in msp:
        cuts = sorted((fa, fb, q) for fa, fb, q in fire_q
                      if fa < b and fb > a)
        cur = a
        for fa, fb, q in cuts:
            if fa > cur:
                linkers.append((cur, min(fa, b)))
            fires.append((max(fa, a), min(fb, b), q))
            cur = max(cur, fb)
        if cur < b:
            linkers.append((cur, b))
    return linkers, fires


def fire_tier_color(q):
    if q is None or q > 0.05:
        return FIRE_ORANGE
    return FIRE_HI if q > 0.01 else FIRE_DKRED


def fire_score_grid(rec, cov, span, start):
    """S_g = -(50/C_g) * sum log10(q_i); 0 when <3 FIREs overlap
    (ft pileup uses -1). Cross-check against `ft pileup` score column."""
    fs, hits = [0.0] * span, [0] * span
    for a, b, q in rec["fire_q"]:
        for g in range(max(a - start, 0), min(b - start, span)):
            hits[g] += 1
            if q and q > 0:
                fs[g] += -math.log10(q)
    return [(50.0 * fs[g] / cov[g] if cov[g] > 0 and hits[g] >= 3 else 0.0)
            for g in range(span)]


# ---- plot skeleton ----------------------------------------------------
def draw_fibers(ax, fibers, start, end, max_fibers=12):
    """Per-molecule rows: black line = aligned DNA; purple = L; tiered
    FIRE rectangles. Row pitch 1.0, block height 0.5-0.56 (paper density:
    a handful of spaced molecules, not every read)."""
    for i, rec in enumerate(fibers[:max_fibers]):
        for a, b in rec["segs"]:
            ax.plot([max(a, start) - start, min(b, end) - start], [i, i],
                    lw=1.2, color=NUC_LINE, solid_capstyle="butt")
        linkers, fires = split_msp_by_fire(rec["msp"], rec["fire_q"])
        for a, b in linkers:
            ax.add_patch(Rectangle((a - start, i - 0.28), b - a, 0.56,
                                   facecolor=LINKER, ec="none"))
        for a, b, q in fires:
            ax.add_patch(Rectangle((a - start, i - 0.25), b - a, 0.50,
                                   facecolor=fire_tier_color(q), ec="none"))
    ax.set_ylim(-0.6, len(fibers[:max_fibers]) - 0.2)
    ax.set_xlim(0, end - start)
    ax.set_xticks([])   # paper chrome: no axes; re-apply to EVERY data row
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)


# draw_element_coverage(ax, cov_grid, start)  -> stack widest FIRST:
#   fire band bottom (red), msp-fire middle (purple), nuc top (grey);
#   opaque fills, ~1 px boundaries (NOT alpha blends).
# draw_fire_score(ax, score) -> ax.fill_between(range(span), score,
#   step="mid", color="#1A1A1A") — true step shape, never smoothed.
# draw_m5cpg(ax, mods) -> ax.vlines(x, 0, h, lw=0.5, color=M5C) — discrete
#   spikes, one per call.


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--locus", required=True,
                   help='"chr:start-end|Name" (1-based inclusive)')
    p.add_argument("--sam", action="append", required=True,
                   help='"Label=path.sam" (repeatable)')
    p.add_argument("--out", required=True)
    p.add_argument("--max-fibers", type=int, default=12)
    p.add_argument("--zoom", action="store_true",
                   help="opt-in: paper-style zoom (grey shadow band across "
                        "all tracks = key region, blue box on the rep fiber "
                        "row = exactly the zoomed interval, dashed funnel "
                        "shadow->zoom ends, shadow continues in the zoom row)")
    p.add_argument("--dpi", type=int, default=200)
    a = p.parse_args()
    coord, name = a.locus.split("|")
    chrom, rng = coord.split(":")
    start, end = (int(x.replace(",", "")) for x in rng.split("-"))
    start -= 1  # internal 0-based half-open
    samples = []
    for spec in a.sam:
        label, path = spec.split("=", 1)
        samples.append((label, read_sam(path, chrom, start, end)))
    # TODO: plot (per-sample block: FIRE score -> coverage -> fibers;
    # m5CpG rows stacked at top; --zoom adds the shadow/box/funnel zoom row
    # per references/fiberseq-figure-semantics.md; place any inset within
    # the data axes bbox), then
    # savefig(f"{a.out}.png", dpi=a.dpi, bbox_inches="tight")
    for label, fibers in samples:
        print(f"{label}: {len(fibers)} primary fibers")


if __name__ == "__main__":
    main()
