"""Robust readers for h5ad files via h5py, for probes too heavy for scanpy.

String columns appear in several HDF5 layouts depending on how the file was
written (anndata categorical, nullable string, plain dataset). Never hardcode
one layout: read_str() detects all of them.

Usage (probe scripts):
    import sys; sys.path.insert(0, <skill_dir>/scripts)
    from h5ad_probe import read_str, csr_layer, col_from_csr
    f = h5py.File(path, 'r')
    leiden = read_str(f['obs']['leiden'])
    indptr, indices, data = csr_layer(f, 'layers/counts')
    ttn = col_from_csr(f, 'Ttn', layer='layers/counts')   # raw counts per cell

CLI smoke: python h5ad_probe.py <file.h5ad>  (prints obs/var keys and shapes)
"""
import sys


def read_str(node):
    """Decode an h5ad string column: categorical {categories|values, codes},
    nullable {values, mask}, {values} alone, or a plain dataset."""
    import h5py
    if isinstance(node, h5py.Group):
        vals_node = node['values'] if 'values' in node else node['categories']
        vals = [v.decode() if isinstance(v, bytes) else str(v) for v in vals_node[:]]
        if 'codes' in node:
            codes = node['codes'][:]
            return [vals[c] if c >= 0 else '' for c in codes]
        if 'mask' in node:
            mask = node['mask'][:]
            return ['' if m else v for v, m in zip(vals, mask)]
        return vals
    arr = node[:]
    return [x.decode() if isinstance(x, bytes) else str(x) for x in arr]


def read_var_names(f):
    vi = f['var']
    k = vi.attrs.get('_index')
    k = k.decode() if isinstance(k, bytes) else str(k)
    return read_str(vi[k])


def csr_layer(f, path='layers/counts'):
    """Return (indptr, indices, data) of a CSR matrix (X or layers/*)."""
    g = f[path]
    return g['indptr'][:], g['indices'][:], g['data'][:]


def col_from_csr(f, gene, layer='layers/counts'):
    """Per-cell raw counts for one gene from a CSR matrix."""
    import numpy as np
    names = read_var_names(f)
    gi = {g_: i for i, g_ in enumerate(names)}
    j = gi.get(gene)
    indptr, indices, data = csr_layer(f, layer)
    n = len(indptr) - 1
    out = np.zeros(n)
    if j is None:
        return out
    ng = np.diff(indptr)
    rows = np.repeat(np.arange(n), ng)
    mask = indices == j
    np.add.at(out, rows[mask], data[mask])
    return out


if __name__ == '__main__':
    import h5py
    f = h5py.File(sys.argv[1], 'r')
    print('uns:', list(f['uns'].keys()))
    print('obs:', list(f['obs'].keys()))
    print('obsm:', list(f['obsm'].keys()))
    f.close()
