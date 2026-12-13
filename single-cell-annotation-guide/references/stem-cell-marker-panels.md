# Stem Cell Marker Panels

"Stem cell marker" is an umbrella spanning biologically distinct panels that
do not substitute for each other. Build dotplot/annotation panels from the
matching tier(s) and label the group explicitly.

| Panel | Genes | When relevant |
|-------|-------|---------------|
| Pluripotency / ESC factors | POU5F1 (OCT4), NANOG, SOX2, KLF4, SALL4, LIN28A/B, DPPA4, DPPA5, ZFP42, PRDM14, TERT | ESC/iPSC cultures, early embryo, reprogramming; mostly silent in adult tissue |
| Epithelial stem/progenitor | SOX9, LGR5, PROM1 (CD133), ALDH1A1, MSI1, LRIG1 | Tissue-resident epithelial progenitors (endometrial epithelium, ovarian surface epithelium, gut crypts) |
| Mesenchymal / perivascular stem cell | SUSD2, MCAM (CD146), PDGFRB, THY1 (CD90), NT5E (CD73), ENG (CD105), CD44 | Adult MSCs; SUSD2/MCAM/PDGFRB is the perivascular signature of human endometrial MSCs; CD73/CD90/CD105 are the ISCT MSC criteria |
| Oogonial / germ cell | DDX4, GDF9, BMP15, KIT, KITLG | Ovary germ line / oocyte direction (oogonial stem cell claims are contested — report as supporting evidence only) |

Rules:

- In adult-tissue studies the tissue stem/progenitor panels carry the
  information; pluripotency factors will usually be all-zero and do not
  answer the stemness question alone.
- When the request names only the umbrella ("干细胞 markers"), present the
  sub-panels as separate groups and confirm scope — or include all when the
  user wants everything. Do not silently pick one tier.
- Check species/annotation naming before finalizing: ortholog names diverge
  (macaque annotation may carry LIN28B but not LIN28A/SOX2) and aliases
  differ (PROM1 vs CD133, MCAM vs CD146). Use the name present in
  `adata.raw.var_names` as the canonical spelling and note the alias in the
  panel label.
