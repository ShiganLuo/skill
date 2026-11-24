#!/usr/bin/env python
"""
<TOOL> algorithm deep-dive demo — companion to <TOOL>算法原理_源码级解析.md

Run:  <abs_env_python> demo_<tool>_pipeline.py [workdir]
Stages mirror the markdown doc section-by-section. Every stage prints:
  1. the formula / decision rule being exercised
  2. the source mapping: file::function (line range)
  3. measured numbers on this run's synthetic data
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

# ---- make the target library importable (local source checkout) ----
TOOL_SRC = "/path/to/tool/checkout"
if TOOL_SRC not in sys.path:
    sys.path.insert(0, TOOL_SRC)

RNG = np.random.default_rng(0xA5EED)   # deterministic; reuse the source's seed if it has one
OUTDIR = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
OUTDIR.mkdir(parents=True, exist_ok=True)
HR = "=" * 78


def banner(title: str) -> None:
    print(f"\n{HR}\n  {title}\n{HR}")


# ============================================================
# Step 0. Synthetic ground truth
# ============================================================
# Keep genuine events FOCAL (<= 20% of units) so the algorithm's
# neutral-reference assumptions hold. Print the ground truth up front so
# the final accuracy table can be checked by eye.
N_UNITS = 400
true_state = np.ones(N_UNITS, dtype=int)  # e.g. all-neutral baseline
true_state[150:170] = 1   # focal event A (20 units)
true_state[260:320] = 5   # focal event B (60 units)


def expected_signal(state, *params):
    """The formula from the report/doc, mirrored from the library source.
    Cite file::function + lines in the docstring."""
    raise NotImplementedError


# ============================================================
# Step N. <pipeline stage>  (file::function, L<start>-<end>)
# ============================================================
# banner("Step N  <stage>")
# 1) print the formula/rule
# 2) print the source mapping
# 3) call the library's INTERNAL function on the synthetic data
# 4) print measured numbers; keep objects needed by later stages


# ============================================================
# Final: truth vs measured accuracy table
# ============================================================
# banner("收官: 每个阶段对真实状态的还原程度")
# print(f"{'真实':<8}{'期望值':>10}{'实测':>12}{'|Δ|':>8}")
# for each ground-truth region: locate the algorithm's output covering its
# midpoint, print expected vs measured and the absolute error.


# ============================================================
# Figure (optional but recommended)
# ============================================================
def make_figure():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # CJK titles need an installed CJK font (check: fc-list :lang=zh),
    # else titles render as tofu boxes. Always vision-check the PNG after.
    plt.rcParams["font.sans-serif"] = ["Noto Sans CJK SC", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    fig, axes = plt.subplots(3, 1, figsize=(11, 9))
    # A. raw observed signal (color by the bias covariate where relevant)
    # B. after correction/normalization
    # C. algorithm output overlaid on the corrected signal
    fig.tight_layout()
    fig.savefig(OUTDIR / "deep_dive_figure.png", dpi=140)
    print(f"\n示意图: {OUTDIR / 'deep_dive_figure.png'}")


make_figure()

# After writing the markdown doc, VERIFY it against this run's output:
#   <env_python> demo_<tool>_pipeline.py > run_output.txt 2>&1; echo $?
#   grep -E "<claimed number pattern>" run_output.txt      # every numeric claim
#   grep -n "^def <name>" <TOOL_SRC>/...                   # every file:line citation
