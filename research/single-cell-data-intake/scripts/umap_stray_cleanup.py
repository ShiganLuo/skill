#!/usr/bin/env python
"""Remove stray cells from a pipeline annotation UMAP and re-render it.

A stray is a cell whose label disagrees with the majority label of its k
nearest neighbours in X_umap — a point of one cell type sitting inside
another type's territory. The figure is re-drawn with the pipeline's own
ScanpyPlotter so house style and label↔color pairing are preserved, the
original PNG is kept as <plot>_original.png, and removed barcodes go to
<table>/<plot>_removed_strays.tsv.

Run inside the scanpy container (host conda envs carry no scanpy):
  apptainer exec --bind /data/16T:/data/16T \
    /data/16T/Database/env/scanpy/scanpy.sif \
    python umap_stray_cleanup.py --h5ad <file.h5ad> \
    --reports <output>_auto_reports [--label-key cell_type] \
    [--plot annotate_umap_cell_type] [--k 30] [--frac-max 1.0] \
    [--pipeline-bin .../Omics/modules/scanpy/bin] [--dry-run]

--frac-max tightens removal to cells whose same-label neighbour fraction is
below the value; 1.0 (default) removes every majority-disagreement, which
cleans inter-cluster interfaces without eating cluster outlines. Use
--dry-run first to see removal counts per (label -> majority) pair.
Plot-level only: the h5ad is never written.
"""

import argparse
import os
import shutil
import sys
from collections import Counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.image as mpimg
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scanpy as sc
from sklearn.neighbors import NearestNeighbors


def detect_strays(umap, labels, k, frac_max):
    """Return (stray_mask, neighbourhood_majority, frac_same_neighbours)."""
    nn = NearestNeighbors(n_neighbors=k + 1).fit(umap)
    _, idx = nn.kneighbors(umap)
    idx = idx[:, 1:]  # drop self
    maj = np.array([Counter(labels[row]).most_common(1)[0][0] for row in idx],
                   dtype=object)
    frac_same = (labels[idx] == labels[:, None]).mean(axis=1)
    stray = (maj != labels) & (frac_same < frac_max)
    return stray, maj, frac_same


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--h5ad", required=True)
    ap.add_argument("--reports", required=True,
                    help="the <output>_auto_reports dir containing plot/ and table/")
    ap.add_argument("--label-key", default="cell_type")
    ap.add_argument("--plot", default="annotate_umap_cell_type")
    ap.add_argument("--k", type=int, default=30)
    ap.add_argument("--frac-max", type=float, default=1.0)
    ap.add_argument("--pipeline-bin",
                    default="/data/16T/luosg/workflow/Omics/modules/scanpy/bin")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    ad = sc.read_h5ad(args.h5ad)
    labels = ad.obs[args.label_key].astype(str).values
    umap = np.asarray(ad.obsm["X_umap"])
    stray, maj, frac_same = detect_strays(umap, labels, args.k, args.frac_max)

    removed = pd.DataFrame({
        "barcode": ad.obs_names.values[stray],
        "original_label": labels[stray],
        "neighbourhood_majority": maj[stray],
        "frac_same_neighbours": frac_same[stray],
    })
    print(f"stray cells: {stray.sum()} / {ad.n_obs}")
    if stray.sum():
        print(removed.groupby(["original_label", "neighbourhood_majority"])
              .size().to_string())
    if args.dry_run:
        return

    plot_dir = os.path.join(args.reports, "plot")
    table_dir = os.path.join(args.reports, "table")
    os.makedirs(table_dir, exist_ok=True)
    tsv = os.path.join(table_dir, f"{args.plot}_removed_strays.tsv")
    removed.to_csv(tsv, sep="\t", index=False)

    # pipeline house style — identical to plot_annotate's annotation UMAPs
    sys.path.insert(0, args.pipeline_bin)
    from plot import ScanpyPlotter  # noqa: E402

    orig = os.path.join(plot_dir, f"{args.plot}.png")
    backup = os.path.join(plot_dir, f"{args.plot}_original.png")
    if not os.path.exists(backup):
        shutil.copy2(orig, backup)

    # subset keeps uns colors + full categorical dtype, so label↔color pairing
    # survives; do not remove_unused_categories unless a type disappears
    ad_clean = ad[~stray].copy()
    plotter = ScanpyPlotter(plot_dir, dpi=300)

    def render(dpi):
        plotter.dpi = dpi
        fig, ax = plt.subplots(figsize=(10, 6))
        plotter._umap(ad_clean, args.label_key, ax=ax,
                      legend_loc="right margin", legend_fontsize=9,
                      legend_fontoutline=1)
        plotter._save(f"{args.plot}.png")

    render(300)
    orig_w = mpimg.imread(backup).shape[1]
    new_w = mpimg.imread(orig).shape[1]
    if abs(new_w - orig_w) > 2:
        # bbox_inches='tight' makes figsize*dpi unreliable — rescale empirically
        render(int(round(300 * orig_w / new_w)))
    print("png:", orig, mpimg.imread(orig).shape[:2],
          "| backup:", backup, mpimg.imread(backup).shape[:2])
    print("removed table:", tsv)


if __name__ == "__main__":
    main()
