"""QC-threshold retention probe for an h5ad count matrix (pre-launch check).

Computes per-cell n_genes / n_counts / pct_mt directly from the h5ad CSR
layers via chunked h5py (no scanpy, low memory) and reports per-criterion and
combined retention for the auto-mode QC thresholds. Run BEFORE launching
scRNAseq.py auto on any matrix whose count scale changed (decontaminated,
subset, downsampled): combined retention below ~70% means the thresholds were
calibrated on a different scale — stop and present the keep-vs-scale fork.

Usage (h5py lives in scanpy.sif):
  apptainer exec --bind /data/16T /data/16T/Database/env/scanpy/scanpy.sif \
    python qc_threshold_check.py <matrix.h5ad> [--layer layers/counts] \
      [-n 800] [-N 6000] [-U 3000] [-t 20]

MT genes follow the pipeline rule: var names uppercased startswith "MT-" or
startswith "mt-".
"""
import argparse

import h5py
import numpy as np

DEFAULT_LAYER = "layers/counts"


def decode_strings(node):
    """Decode an anndata var column: plain dataset, nullable-string-array, or categorical."""
    if isinstance(node, h5py.Group):
        if "values" in node:
            arr = node["values"][:]
        else:
            arr = node["categories"][:][node["codes"][:]]
    else:
        arr = node[:]
    return np.array([x.decode() if isinstance(x, bytes) else str(x) for x in arr])


def var_names(f):
    """Gene names from the var index, whatever encoding anndata used."""
    var = f["var"]
    key = var.attrs.get("_index")
    if isinstance(key, bytes):
        key = key.decode()
    if not key or key not in var:
        for cand in ("_index", "index", "gene_barcode", "gene_name"):
            if cand in var:
                key = cand
                break
    return decode_strings(var[key])


def per_cell_metrics(f, layer):
    """Chunked CSR scan returning (n_genes, n_counts, pct_mt) per cell."""
    g = f[layer] if layer in f else f["X"]
    indptr = g["indptr"][:]
    data = g["data"][:]
    indices = g["indices"][:]
    names = var_names(f)
    mt = np.array([s.upper().startswith("MT-") or s.startswith("mt-") for s in names])
    n = len(indptr) - 1
    n_genes = np.diff(indptr)
    n_counts = np.zeros(n)
    mt_sum = np.zeros(n)
    rows = np.repeat(np.arange(n), n_genes)
    np.add.at(n_counts, rows, data)
    np.add.at(mt_sum, rows[mt[indices]], data[mt[indices]])
    pct_mt = np.where(n_counts > 0, mt_sum / np.maximum(n_counts, 1) * 100, 0.0)
    return n_genes, n_counts, pct_mt


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("h5ad")
    p.add_argument("--layer", default=DEFAULT_LAYER)
    p.add_argument("-n", "--min-genes", type=int, default=800)
    p.add_argument("-N", "--max-genes", type=int, default=6000)
    p.add_argument("-U", "--min-counts", type=int, default=3000)
    p.add_argument("-t", "--max-pct-mt", type=float, default=20.0)
    args = p.parse_args()
    with h5py.File(args.h5ad, "r") as f:
        layer = args.layer if args.layer in f else "X"
        n_genes, n_counts, pct_mt = per_cell_metrics(f, layer)
    checks = {
        f"n_genes>={args.min_genes}": n_genes >= args.min_genes,
        f"n_genes<={args.max_genes}": n_genes <= args.max_genes,
        f"n_counts>={args.min_counts}": n_counts >= args.min_counts,
        f"pct_mt<={args.max_pct_mt}": pct_mt <= args.max_pct_mt,
    }
    print(f"layer={layer} cells={len(n_genes)} median genes={np.median(n_genes):.0f} "
          f"counts={np.median(n_counts):.0f} pct_mt={np.median(pct_mt):.2f}")
    for name, mask in checks.items():
        print(f"  {name}: {mask.mean():.1%}")
    combined = np.logical_and.reduce(list(checks.values()))
    binding = min(checks.items(), key=lambda kv: kv[1].mean())
    print(f"combined retention: {combined.mean():.1%} ({combined.sum()} cells)")
    print(f"binding criterion: {binding[0]} ({binding[1].mean():.1%})")
    if combined.mean() < 0.70:
        print("BELOW 70%: thresholds were calibrated on a different count scale — "
              "stop and present the keep-vs-scale fork before running auto mode.")


if __name__ == "__main__":
    main()
