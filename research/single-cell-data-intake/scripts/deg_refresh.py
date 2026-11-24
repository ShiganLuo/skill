"""Refresh DEG artifacts after cell removal on a pipeline-produced h5ad.

Mirrors the scanpy auto-mode DEG step (modules/scanpy/bin/scRNAseq.py)
exactly: Wilcoxon on the grouping key with the TE/structural-RNA-filtered
raw swapped in for the call when the original run used --skip-te. Rewrites
``uns['rank_genes_groups']``, exports the full ranked table, and re-renders
only the DEG plots (the annotation UMAPs are unaffected by uns changes).

Usage (inside the scanpy container):
    apptainer exec --bind /data/16T:/data/16T \
        /data/16T/Database/env/scanpy/scanpy.sif \
        python deg_refresh.py <input.h5ad> \
            -p <..._auto_reports/plot> \
            -d <..._auto_reports/table/deg_rank_genes_groups_leiden.tsv>
"""
import argparse
import os
import shutil
import sys

import anndata
import scanpy as sc

_NON_TE_TYPES = ["TE", "rRNA", "misc_RNA", "snRNA", "snoRNA"]
_PLOTTER_BIN = "/data/16T/luosg/workflow/Omics/modules/scanpy/bin"


def _next_backup(path: str) -> str:
    """Return the next free ``<path>.bak<N>`` name (never overwrites)."""
    n = 1
    while True:
        cand = f"{path}.bak{n if n > 1 else ''}"
        if not os.path.exists(cand):
            return cand
        n += 1


def main() -> None:
    p = argparse.ArgumentParser(
        description="Recompute DEG in the pipeline's feature space and "
                    "refresh the DEG report artifacts.")
    p.add_argument("input", help="h5ad to recompute on (modified in place)")
    p.add_argument("-g", "--group", default="leiden",
                   help="obs column to group by; must match the stale "
                        "result's grouping (default: leiden)")
    p.add_argument("-k", "--keep-te", action="store_true",
                   help="keep TE/structural-RNA features in the DEG raw "
                        "(default: exclude, matching auto --skip-te)")
    p.add_argument("-p", "--plot-dir", default="",
                   help="report plot dir; empty skips plot re-rendering")
    p.add_argument("-d", "--deg-tsv", default="",
                   help="output TSV for the full ranked table")
    p.add_argument("-r", "--annotation-report", default="",
                   help="optional table/annotation_report.tsv for the "
                        "top-5 verification")
    args = p.parse_args()

    # Backup-first gate: nothing is modified before the copy is verified.
    backup = _next_backup(args.input)
    shutil.copy2(args.input, backup)
    assert os.path.getsize(backup) == os.path.getsize(args.input), \
        "backup size mismatch"
    print(f"[backup] {backup}")

    ad = sc.read_h5ad(args.input)
    print("input:", ad.shape)

    _orig_raw = None
    if not args.keep_te and "gene_type" in ad.raw.var.columns:
        _orig_raw = ad.raw
        te_mask = ~ad.raw.var["gene_type"].isin(_NON_TE_TYPES)
        ad._raw = ad.raw[:, te_mask].copy()
        print(f"DEG raw: {_orig_raw.shape[1]} -> {ad.raw.shape[1]} genes "
              "(TE/structural-RNA excluded)")
    sc.tl.rank_genes_groups(ad, args.group, method="wilcoxon", use_raw=True)
    if _orig_raw is not None:
        ad._raw = _orig_raw

    groups = list(ad.uns["rank_genes_groups"]["names"].dtype.names)
    print("groups:", len(groups))

    if args.deg_tsv:
        os.makedirs(os.path.dirname(args.deg_tsv) or ".", exist_ok=True)
        sc.get.rank_genes_groups_df(ad, group=None).to_csv(
            args.deg_tsv, sep="\t", index=False)
        print("DEG TSV:", args.deg_tsv)

    if args.plot_dir:
        sys.path.insert(0, _PLOTTER_BIN)
        from plot import ScanpyPlotter
        plotter = ScanpyPlotter(args.plot_dir, dpi=300)
        plotter.plot_annotate(ad, marker_file="", annotate_group=args.group,
                              annotation_keys=[],
                              score_col="celltypist_score",
                              has_rank_genes=True)
        print("plots refreshed: annotate_rank_genes_groups.png, "
              "annotate_deg_dotplot.png")

    anndata.settings.allow_write_nullable_strings = True
    tmp = args.input + ".tmp"
    ad.write_h5ad(tmp, compression="gzip")
    os.replace(tmp, args.input)
    print("[write] h5ad rewritten")

    v = sc.read_h5ad(args.input)
    assert v.shape == ad.shape
    assert list(v.uns["rank_genes_groups"]["names"].dtype.names) == groups
    if args.annotation_report and os.path.exists(args.annotation_report):
        import pandas as pd
        rep = pd.read_csv(args.annotation_report, sep="\t")
        row = rep[rep["cluster"].astype(str) == groups[0]]
        if len(row):
            expected = [g.strip() for g in
                        str(row["top_markers"].iloc[0]).split(";")][:5]
            got = sc.get.rank_genes_groups_df(
                v, group=groups[0]).head(5)["names"].tolist()
            print("verify cluster", groups[0], "top5:", got)
            print("annotation_report top5:", expected)
            assert got == expected, "top markers disagree with annotation_report"
    print("verified:", v.shape, "| OK")


if __name__ == "__main__":
    main()
