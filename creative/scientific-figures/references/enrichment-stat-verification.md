# Enrichment stat verification (ORA / GSEA)

Verify any ORA or GSEA claim before it goes on a figure or into thesis
text. Recipe and conventions for enrichment evidence figures.

## What each test actually answers

- **ORA** (hypergeometric on the thresholded up/down list, e.g.
  `kegg_up.csv`): is the set over-represented among genes past the DEG
  threshold? Driven by a handful of strong genes.
- **GSEA** (weighted KS over the full ranking): does the whole set skew
  toward one end of the ranking? A few strong hits at the top plus the
  rest scattered gives a positive ES but weak permutation significance —
  the classic "ORA significant, GSEA not" pattern. State which claim the
  figure makes; the two are not interchangeable.

## Verify a GSEA significance claim (gene-set permutation, fgsea-style)

From the figure's own ranked table (gene, stat): weighted running ES with
w=|stat|, hit increment `w_i/sum(w_hits)`, miss `-1/(N-Nh)`,
ES = running value at max |running|. Null = 10,000 random gene sets of
size Nh drawn from the N ranked genes. NES = ES / mean(null ES of same
sign). Empirical p = (#{same-sign null >= ES} + 1) / (#{same-sign null}
+ 1).

```python
import numpy as np
w = np.abs(stat)                      # stat: ranked metric, N values
hits = in_set                          # bool mask, Nh True
N, n_hit = len(stat), int(hits.sum())
def es_for(idx):
    h = np.zeros(N, bool); h[idx] = True
    r = np.cumsum(np.where(h, w / w[h].sum(), -1.0 / (N - h.sum())))
    return r[np.argmax(np.abs(r))]
obs = es_for(np.flatnonzero(hits))
rng = np.random.default_rng(42)
null = np.array([es_for(rng.choice(N, n_hit, replace=False)) for _ in range(10000)])
pos = null[null > 0]
nes, p = obs / pos.mean(), (np.sum(pos >= obs) + 1) / (len(pos) + 1)
```

Run three weightings (|Wald stat|, |log2FC|, unweighted KS). Claim
"n.s." only when ALL agree; any scheme reaching p<0.001 means the
premise is wrong — never build a "not significant" figure over a
significant test. Conversely a positive ES alone proves nothing; report
NES and empirical p.

## Reporting terms (project conventions)

- Pipeline GSEA figures (`modules/function/bin/gsea.r`, fgsea) subtitle:
  `NES = ..., adj.P = ...`. Axis labels across the figure series use
  `padj` (figure-labels rule) — never mix "adjusted p"/"padj"/"adj.P"
  inside one series; a pipeline figure with a deviant term is a pipeline
  change, not license for a third variant.
- ORA tables (clusterProfiler-style): GeneRatio, BgRatio, pvalue,
  p.adjust, qvalue. Quote GeneRatio vs BgRatio when explaining what ORA
  saw (e.g. 12/261 vs 175/10635).

## Input provenance for Omics enrichment figures

Trace by grepping the repo for the output filename, not by guessing from
the path shape:

- `*_DEG.csv` under `diff/pseudobulk/...` <- modules/scanpy rule
  `scanpy_pseudobulk` (bin pseudobulk.py, pydeseq2).
- `up_genes.txt`, `kegg_up.csv`, `go_up.csv` under `function/go_kegg/...`
  <- modules/function pseudobulk_go (rule `function_pseudobulk_go`, bin
  `modules/function/bin/go-kegg.r`); ORA thresholds are that rule's
  `lfc_cut` / `p_cut` params.
- Gene sets (`*.gmt`) <- `/data/16T/Database/Reference/geneset/` (manual
  reference, not pipeline output).
- DEG direction gotcha: pydeseq2 `contrast=["condition", treat, ref]` ->
  positive log2FC = up in the EXPERIMENTAL group (2nd name in the
  contrast key). Confirm before wording "up with age" in thesis text.
