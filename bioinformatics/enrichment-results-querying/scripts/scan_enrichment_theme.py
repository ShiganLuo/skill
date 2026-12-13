#!/usr/bin/env python3
"""Scan a GO/KEGG enrichment result tree for a biological theme.

Usage:
  python scan_enrichment_theme.py ROOT [--pattern REGEX] [--padj 0.05] [--out hits.json]

Expected layout (Omics pseudobulk function output):
  ROOT/<layer>/<tissue>/<comparison>/<celltype>/{go,kegg}_{up,down}.csv
ROOT may be any ancestor of the unit dirs: path context (level/tissue/
comparison/celltype) aligns to the LAST four components of the relative
path, so per-hit celltype survives even when ROOT is the comparison dir.
clusterProfiler-style columns: ID, Description, GeneRatio, BgRatio,
pvalue, p.adjust, qvalue, geneID, Count (KEGG adds category, subcategory).

Prints: total rows scanned, hit count, unique matched terms, then every
significant hit sorted by p.adjust. Optionally dumps ALL hits (significant
and not) as JSON to --out.
"""
import argparse
import csv
import json
import os
import re

DEFAULT_PATTERN = (
    r'aging|ageing|senescen|longevity|telomer|lifespan|age[- ]related|老化|衰老'
)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('root', help='enrichment result tree root')
    ap.add_argument('--pattern', default=DEFAULT_PATTERN,
                    help='case-insensitive regex over Description')
    ap.add_argument('--padj', type=float, default=0.05,
                    help='significance threshold on p.adjust (default 0.05)')
    ap.add_argument('--out', default=None,
                    help='write all hits as JSON to this path')
    args = ap.parse_args()

    pat = re.compile(args.pattern, re.I)
    hits = []
    rows_total = 0

    for dirpath, _dirs, files in os.walk(args.root):
        for fname in sorted(files):
            if not fname.endswith('.csv'):
                continue
            path = os.path.join(dirpath, fname)
            rel = os.path.relpath(path, args.root).split(os.sep)
            # unit dirs = the last four path components, whatever root's depth
            ctx = ([''] * 4 + rel[:-1])[-4:]
            level, tissue, comparison, celltype = ctx
            direction = 'up' if '_up' in fname else 'down'
            db = 'GO' if fname.lower().startswith('go') else 'KEGG'
            with open(path, newline='') as fh:
                for row in csv.DictReader(fh):
                    rows_total += 1
                    desc = row.get('Description', '')
                    if not pat.search(desc):
                        continue
                    try:
                        padj = float(row.get('p.adjust', '1'))
                    except ValueError:
                        padj = 1.0
                    hits.append({
                        'level': level,
                        'tissue': tissue,
                        'comparison': comparison,
                        'celltype': celltype,
                        'db': db,
                        'direction': direction,
                        'ID': row.get('ID', ''),
                        'Description': desc,
                        'pvalue': row.get('pvalue', ''),
                        'p.adjust': row.get('p.adjust', ''),
                        'qvalue': row.get('qvalue', ''),
                        'GeneRatio': row.get('GeneRatio', ''),
                        'Count': row.get('Count', ''),
                        'geneID': row.get('geneID', ''),
                        'sig': padj < args.padj,
                    })

    print('total enrichment rows scanned:', rows_total)
    sig = [h for h in hits if h['sig']]
    print(f'theme hits: {len(hits)} | significant (padj<{args.padj:g}): {len(sig)}')
    print()
    print('unique matched terms:')
    for d in sorted({h['Description'] for h in hits}):
        print(' -', d)
    print()
    print('=== SIGNIFICANT hits (most significant first) ===')
    for h in sorted(sig, key=lambda x: float(x['p.adjust'])):
        print(
            f"[{h['level']}] {h['tissue']} | {h['comparison']} | {h['celltype']}"
            f" | {h['db']}_{h['direction']} | {h['ID']} {h['Description']}"
            f" | padj={float(h['p.adjust']):.3g} p={float(h['pvalue']):.3g}"
            f" n={h['Count']} ({h['GeneRatio']})"
        )

    if args.out:
        with open(args.out, 'w') as fh:
            json.dump(hits, fh, indent=1, ensure_ascii=False)
        print('\nsaved:', args.out)


if __name__ == '__main__':
    main()
