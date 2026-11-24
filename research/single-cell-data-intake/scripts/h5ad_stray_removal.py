#!/usr/bin/env python
"""Data-level stray removal: drop stray barcodes from an h5ad, re-render plots.

Companion to umap_stray_cleanup.py (plot-level). When the user asks for the
fix in the data ("在数据层面清除"), this subsets the stray cells out of the
h5ad and re-renders every annotation UMAP, backup-first:

  1. h5ad -> <file>.bak<N> (next free N) and each plot -> <plot>_original.png,
     copy sizes verified BEFORE any modification
  2. strays come from the plot-level run's TSV (barcodes the user approved
     seeing removed) or are re-detected with the same kNN majority rule
  3. subset, restore uns['*_colors'] (subsetting can drop them), write to
     .tmp with gzip + nullable-strings opt-in, os.replace onto the target
  4. re-render through the pipeline ScanpyPlotter, resolution matched to the
     backed-up PNG, then read the h5ad back and verify

Run inside the scanpy container (host conda envs carry no scanpy):
  apptainer exec --bind /data/16T:/data/16T \
    /data/16T/Database/env/scanpy/scanpy.sif \
    python h5ad_stray_removal.py --h5ad <file.h5ad> \
    --reports <output>_auto_reports [--removed-tsv <plot>_removed_strays.tsv] \
    [--label-keys cell_type llm_label] [--k 30] [--frac-max 1.0] \
    [--pipeline-bin .../Omics/modules/scanpy/bin] [--dry-run]

--dry-run prints removal counts and exits without touching anything.
"""

import argparse
import os
import shutil
import sys
from collections import Counter

import anndata
import matplotlib
matplotlib.use("Agg")
import matplotlib.image as mpimg
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scanpy as sc
from sklearn.neighbors import NearestNeighbors


def detect_strays(umap, labels, k, frac_max):
    """Same rule as umap_stray_cleanup.py: kNN majority label disagrees."""
    nn = NearestNeighbors(n_neighbors=k + 1).fit(umap)
    _, idx = nn.kneighbors(umap)
    idx = idx[:, 1:]  # drop self
    maj = np.array([Counter(labels[row]).most_common(1)[0][0] for row in idx],
                   dtype=object)
    frac_same = (labels[idx] == labels[:, None]).mean(axis=1)
    stray = (maj != labels) & (frac_same < frac_max)
    return stray, maj, frac_same


def next_backup(path):
    """<path>.bak<N> at the next free N — never overwrite an existing backup."""
    n = 1
    while os.path.exists(f"{path}.bak{n}"):
        n += 1
    return f"{path}.bak{n}"


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--h5ad", required=True)
    ap.add_argument("--reports", required=True,
                    help="the <output>_auto_reports dir containing plot/ and table/")
    ap.add_argument("--removed-tsv", default=None,
                    help="TSV from the plot-level run (needs a 'barcode' column); "
                         "re-detected with the kNN rule when omitted")
    ap.add_argument("--label-keys", nargs="+", default=["cell_type", "llm_label"],
                    help="obs columns to re-render as annotate_umap_<key>.png")
    ap.add_argument("--k", type=int, default=30)
    ap.add_argument("--frac-max", type=float, default=1.0)
    ap.add_argument("--pipeline-bin",
                    default="/data/16T/luosg/workflow/Omics/modules/scanpy/bin")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    ad = sc.read_h5ad(args.h5ad)
    labels = ad.obs[args.label_keys[0]].astype(str).values

    if args.removed_tsv:
        barcodes = set(pd.read_csv(args.removed_tsv, sep="\t")["barcode"])
        missing = barcodes - set(ad.obs_names)
        assert not missing, f"barcodes not in h5ad: {sorted(missing)[:5]}"
        stray = ad.obs_names.isin(barcodes).values
        maj = frac_same = np.empty(0)
    else:
        stray, maj, frac_same = detect_strays(
            np.asarray(ad.obsm["X_umap"]), labels, args.k, args.frac_max)

    removed = pd.DataFrame({
        "barcode": ad.obs_names.values[stray],
        "original_label": labels[stray],
    })
    if len(maj):
        removed["neighbourhood_majority"] = maj[stray]
        removed["frac_same_neighbours"] = frac_same[stray]
    print(f"stray cells: {stray.sum()} / {ad.n_obs}")
    if stray.sum():
        cols = [c for c in ("original_label", "neighbourhood_majority")
                if c in removed]
        print(removed.groupby(cols).size().to_string())
    if args.dry_run:
        return
    assert stray.sum(), "nothing to remove"

    plot_dir = os.path.join(args.reports, "plot")
    table_dir = os.path.join(args.reports, "table")
    os.makedirs(table_dir, exist_ok=True)
    tsv = os.path.join(table_dir,
                       f"annotate_umap_{args.label_keys[0]}_removed_strays.tsv")
    removed.to_csv(tsv, sep="\t", index=False)

    # ---- backup-first gate: copies verified BEFORE any modification ----
    h5ad_bak = next_backup(args.h5ad)
    shutil.copy2(args.h5ad, h5ad_bak)
    assert os.path.getsize(h5ad_bak) == os.path.getsize(args.h5ad), \
        "h5ad backup size mismatch"
    print("backup h5ad:", h5ad_bak)

    plots = [f"annotate_umap_{k}" for k in args.label_keys]
    backups = {}
    for name in plots:
        orig = os.path.join(plot_dir, f"{name}.png")
        bak = os.path.join(plot_dir, f"{name}_original.png")
        if not os.path.exists(bak):
            shutil.copy2(orig, bak)
        backups[name] = bak
        print("backup plot:", bak)

    # ---- subset + restore color maps (subsetting can drop them) ----
    colors = {k: list(v) for k, v in ad.uns.items() if k.endswith("_colors")}
    ad_clean = ad[~stray].copy()
    for k, v in colors.items():
        ad_clean.uns[k] = v
    print("after:", ad_clean.shape)

    # nullable-string columns (e.g. /raw/var gene_barcode) refuse to write
    # unless opted in; pipeline originals are gzip-compressed -> match both
    anndata.settings.allow_write_nullable_strings = True
    tmp = args.h5ad + ".tmp"
    ad_clean.write_h5ad(tmp, compression="gzip")
    os.replace(tmp, args.h5ad)
    print("h5ad rewritten:", args.h5ad)

    # ---- re-render via the pipeline plotter, match backup resolution ----
    sys.path.insert(0, args.pipeline_bin)
    from plot import ScanpyPlotter  # noqa: E402

    ad_new = sc.read_h5ad(args.h5ad)
    for k, v in colors.items():
        ad_new.uns[k] = v
    for key, name in zip(args.label_keys, plots):
        plotter = ScanpyPlotter(plot_dir, dpi=300)

        def render(dpi, name=name, key=key, plotter=plotter):
            plotter.dpi = dpi
            fig, ax = plt.subplots(figsize=(10, 6))
            plotter._umap(ad_new, key, ax=ax, legend_loc="right margin",
                          legend_fontsize=9, legend_fontoutline=1)
            plotter._save(f"{name}.png")

        render(300)
        orig_path = os.path.join(plot_dir, f"{name}.png")
        orig_w = mpimg.imread(backups[name]).shape[1]
        new_w = mpimg.imread(orig_path).shape[1]
        if abs(new_w - orig_w) > 2:
            render(int(round(300 * orig_w / new_w)))
        print("png:", orig_path, mpimg.imread(orig_path).shape[:2])

    # ---- read-back verification ----
    v = sc.read_h5ad(args.h5ad)
    assert v.shape[0] == ad.n_obs - stray.sum(), "cell count mismatch"
    assert set(removed["barcode"]).isdisjoint(set(v.obs_names)), "strays remain"
    for key in args.label_keys:
        assert v.obs[key].nunique() == ad.obs[key].nunique(), "label type lost"
    for k, val in colors.items():
        assert sorted(v.uns[k]) == sorted(val), f"{k} changed"
    print("verified: strays absent, label types and colors intact")
    print("removed table:", tsv)


if __name__ == "__main__":
    main()
