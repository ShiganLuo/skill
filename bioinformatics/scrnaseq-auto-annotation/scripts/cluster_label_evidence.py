#!/usr/bin/env python3
"""Evidence probe for cell-type label disputes (keep / split / relabel).

For the named leiden clusters, prints in one pass:
  1. top DEG names (uns['rank_genes_groups'], if present)
  2. marker stats for --genes: mean log1p + pct expressing (from adata.raw)
  3. kNN connectivity weight composition (obsp['connectivities']) — the
     internal-weight share tells whether two same-type islands are
     graph-isolated populations or merely a layout artifact
  4. sample_id composition (batch-artifact check)
  5. locus uniformity probe for --locus-prefix (multi-mapping artifact:
     identical per-cell values across every gene of a homologous locus)

h5py + numpy only (no scanpy/anndata import), read-only. Run inside the
scanpy container:

  apptainer exec --bind /data/16T /data/16T/Database/env/scanpy/scanpy.sif \
    python cluster_label_evidence.py <file.h5ad> --clusters 19 21 30 \
    --genes Car4,Ednrb,Efnb2 --locus-prefix Pcdha

Loads the CSR arrays into RAM (~0.5 GB on a 40k-cell matrix).
Handles h5ad layout quirks: obs categorical columns as {codes, categories}
groups; the raw/var index column named by attrs['_index'] and stored as a
nullable string group ({values[, mask]}) or a plain dataset; X as CSR groups.
"""
import argparse
import sys
from collections import defaultdict

import h5py
import numpy as np


def read_str(g):
    if isinstance(g, h5py.Dataset):
        return [v.decode() if isinstance(v, bytes) else str(v) for v in g[()]]
    keys = list(g.keys())
    if 'values' in keys:
        return [v.decode() if isinstance(v, bytes) else str(v)
                for v in g['values'][:]]
    if 'categories' in keys and 'codes' in keys:
        cats = [c.decode() if isinstance(c, bytes) else str(c)
                for c in g['categories'][:]]
        return [cats[c] if c >= 0 else 'NA' for c in g['codes'][:]]
    raise RuntimeError(f'unknown string column layout: {keys}')


def obs_col(f, name):
    return read_str(f['obs'][name])


def var_index(f, root):
    g = f[root]['var']
    key = g.attrs.get('_index')
    if key is not None:
        key = key.decode() if isinstance(key, bytes) else str(key)
    else:
        key = '_index' if '_index' in g else ('index' if 'index' in g else None)
    if key is None:
        raise RuntimeError(f'no index column in {root}/var (keys: {list(g.keys())})')
    return read_str(g[key])


def csr_parts(node):
    if not isinstance(node, h5py.Group):
        raise RuntimeError(f'expected CSR group, got {type(node).__name__}')
    return (np.asarray(node['data']), np.asarray(node['indices']),
            np.asarray(node['indptr']))


def row_values(indptr, indices, data, row, wanted):
    s, e = indptr[row], indptr[row + 1]
    idx, dat = indices[s:e], data[s:e]
    m = np.isin(idx, list(wanted))
    return dict(zip(idx[m].tolist(), dat[m].tolist()))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('h5ad')
    ap.add_argument('--clusters', nargs='+', required=True,
                    help='leiden cluster ids to inspect')
    ap.add_argument('--genes', default='',
                    help='comma-separated genes for the marker stats table')
    ap.add_argument('--locus-prefix', default='',
                    help='gene-name prefix of a homologous locus to probe')
    ap.add_argument('--sample-col', default='sample_id')
    ap.add_argument('--n-deg', type=int, default=30)
    args = ap.parse_args()

    f = h5py.File(args.h5ad, 'r')
    le = obs_col(f, 'leiden')
    ct = obs_col(f, 'cell_type') if 'cell_type' in f['obs'] else None
    sid = (obs_col(f, args.sample_col) if args.sample_col in f['obs'] else None)

    # 1. top DEG
    rgg = f['uns']['rank_genes_groups']['names'] \
        if 'rank_genes_groups' in f['uns'] else None
    for cl in args.clusters:
        label = ct[le == cl][0] if ct is not None else '?'
        if rgg is not None and cl in rgg.dtype.names:
            names = [n.decode() if isinstance(n, bytes) else str(n)
                     for n in rgg[cl][:args.n_deg]]
            print(f'== C{cl} ({label}) top{args.n_deg} DEG:')
            print('  ' + ','.join(names))
        else:
            print(f'== C{cl} ({label}) top{args.n_deg} DEG: <rank_genes_groups missing>')

    raw = f['raw'] if 'raw' in f else f
    names = var_index(f, 'raw' if 'raw' in f else 'var_root') if 'raw' in f \
        else var_index(f, '.')
    gene_pos = {}
    for i, g in enumerate(names):
        gene_pos.setdefault(g, i)
    data, indices, indptr = csr_parts(raw['X'])

    # 2. marker stats
    genes = [g for g in args.genes.split(',') if g]
    if genes:
        cols = {gene_pos[g]: g for g in genes if g in gene_pos}
        missing = [g for g in genes if g not in gene_pos]
        if missing:
            print('genes missing from matrix:', missing)
        print('\n== marker stats (mean_log1p/pct_expr) ==')
        print('gene'.ljust(10) + ''.join(f'C{cl}'.rjust(13) for cl in args.clusters))
        for g in genes:
            if g not in gene_pos:
                continue
            line = g.ljust(10)
            for cl in args.clusters:
                rows = np.where(le == cl)[0]
                hits = [row_values(indptr, indices, data, r, cols).get(gene_pos[g], 0.0)
                        for r in rows]
                line += f'{sum(hits) / len(rows):.2f}/{sum(v > 0 for v in hits) / len(rows):.2f}'.rjust(13)
            print(line)

    # 3. kNN composition
    if 'obsp' in f and 'connectivities' in f['obsp']:
        cd, ci, cp = csr_parts(f['obsp']['connectivities'])
        print('\n== kNN connectivity composition (top 6 neighbor clusters by weight) ==')
        for cl in args.clusters:
            rows = np.where(le == cl)[0]
            tot = defaultdict(float)
            for r in rows:
                for nb, w in zip(ci[cp[r]:cp[r + 1]], cd[cp[r]:cp[r + 1]]):
                    tot[le[nb]] += float(w)
            s = sum(tot.values())
            top = sorted(tot.items(), key=lambda kv: -kv[1])[:6]
            print(f'  C{cl} (n={len(rows)}): ' +
                  ', '.join(f'{k}:{v / s:.2f}' for k, v in top))

    # 4. sample composition
    if sid is not None:
        print(f'\n== {args.sample_col} composition ==')
        for cl in args.clusters:
            rows = np.where(le == cl)[0]
            cnt = defaultdict(int)
            for r in rows:
                cnt[sid[r]] += 1
            tot = len(rows)
            print(f'  C{cl} (n={tot}): ' + ', '.join(
                f'{k}:{v / tot:.2f}' for k, v in sorted(cnt.items(), key=lambda kv: -kv[1])))

    # 5. locus uniformity probe
    if args.locus_prefix:
        lidx = [gene_pos[g] for g in names
                if g.startswith(args.locus_prefix)][:40]
        print(f'\n== locus probe {args.locus_prefix}* : {len(lidx)} genes in matrix ==')
        if not lidx:
            print('  no genes with that prefix')
        else:
            rows = np.concatenate([np.where(le == cl)[0] for cl in args.clusters])
            uniform = 0
            expressed = 0
            for r in rows:
                vals = row_values(indptr, indices, data, r, lidx)
                present = [vals.get(gi, 0.0) for gi in lidx]
                if any(v > 0 for v in present):
                    expressed += 1
                if len(set(present)) == 1:
                    uniform += 1
            print(f'  cells checked: {len(rows)}')
            print(f'  cells with ANY locus gene detected: {expressed} '
                  f'({expressed / len(rows):.2%})')
            print(f'  cells with IDENTICAL value across all locus genes: {uniform} '
                  f'({uniform / len(rows):.2%})')
            print('  high uniformity + near-100% vs 0% prevalence = '
                  'multi-mapping artifact, not an expression program')
    f.close()


if __name__ == '__main__':
    sys.exit(main())
