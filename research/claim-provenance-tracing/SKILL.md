---
name: claim-provenance-tracing
description: Use when locating source data behind a claim or number.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [provenance, audit, omics, verification]
    related_skills: [thesis-results-writing, scrnaseq-hypothesis-verification]
---

# Claim Provenance Tracing (数据溯源)

Locate the exact data file behind a number/claim stated in the user's
analysis docs (roadmap Q-tables, review docs, PPT bullets, thesis prose)
and verify the number still reproduces from it. Deliverable: the full
provenance chain with absolute paths + an in-session recount, and an
honest verdict on what is currently traceable.

## When to Use

- "数据支持路径在哪里" / "这个数字从哪来的" / "图上这个统计量的源数据在哪".
- Before copying any number out of an existing doc into a new deliverable.

## Procedure

1. Identify the claim exactly (number, filter, contrast) in its home doc.
   Planning/summary docs state claims WITHOUT data paths — the provenance
   chain is: 汇总文档 → 口径文档 (`ANALYSIS_METHODS.md` / README shipped
   beside the figures) → 出图脚本 → 源数据表.
2. Read the 口径文档 section that owns the claim: it names the source
   tables and the exact 口径 (filter, denominator), usually with SHORTHAND
   relative paths (e.g. `analysis/results/DEG/...`).
3. Resolve the absolute path from the figure script's hardcoded path
   constants (`B = "/data/..."` in `plot_*.py` beside the figure) — grep
   the figure dir's scripts for path constants. The script is the
   authoritative resolver of the shorthand and also encodes the claim's
   contrast selector (comparison-name substring match), which is part of
   the 口径. Example chain shape: roadmap row → `ANALYSIS_METHODS.md`
   §N.N → `plot_figN_*.py` path constant → `all_pseudobulk_DEG.csv` /
   `*_da.csv`.
4. Verify + recount BEFORE reporting: assert the file exists, then
   recompute the claimed numbers in-session (row count under the stated
   filter, quoted log2FC/padj, grouped counts like 15/27 — replicate the
   grouping too).
5. Version-drift check (mandatory when any recount disagrees): pipeline
   reruns replace results trees wholesale, and the same filename under
   two trees can be different annotation versions. Fingerprint the
   version by contrast names and nomenclature (e.g. 12 类 vs 17 类
   cell-type annotation); a same-filter row-count mismatch is the
   fingerprint of a wrong tree, not a wrong filter.
6. Report the chain claim → 口径 doc section → script → table (absolute
   path) plus the recomputed values. If a source table is gone, say so
   and name what remains traceable (figure, script, 复核 records) — never
   present a dead path as the data support.

## Pitfalls

- **Never stop at the 口径文档's shorthand path.** It names tables by
  relative path under a base dir that gets renamed or replaced between
  runs; only the figure script's hardcoded constant pins the absolute
  path that produced the number.
- **A doc-cited path is not a data support until it exists AND the number
  recounts from it.** Reruns leave surviving docs pointing at the dead
  tree, and the doc's numbers then silently match no on-disk table.
- **Same filename ≠ same table.** Result tables repeat per tree and per
  annotation version (`all_pseudobulk_DEG.csv` exists many times over);
  match contrast names and nomenclature to the version that produced the
  claim before treating any copy as the source.
- **Recount with the claim's filter AND the source script's contrast
  selector over the verified tree.** The filter alone (e.g.
  padj<0.05 & |log2FC|>1) on the wrong contrast or wrong tree yields
  confident wrong counts.
- **复核/review records are derived evidence, not data.** They carry the
  last verified values and can support a claim whose table is gone, but
  label them as derived and keep the traceability gap visible.
