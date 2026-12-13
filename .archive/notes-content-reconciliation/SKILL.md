---
name: notes-content-reconciliation
description: "Use when a master note and its split chapters both exist."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [obsidian, notes, dedupe, backfill, reconciliation, diff]
---

# Notes Content Reconciliation (master ↔ split chapters)

## When to Use

A vault contains e.g. `数学笔记old.md` + `数学笔记全.md` (monoliths) next to
`01.方程求解.md` … `20.高等数学.md` (chapters split out of a monolith), and
the user asks to 把章节没有记录的内容补齐 / 去重 / merge. Same shape appears
whenever someone splits a big note but keeps the originals. Related but
distinct from `vault-structure-reorganization` (that one changes folder
*shape*; this one reconciles *content* between two file sets).

## The trap

The naive read ("masters are bigger ⇒ lots is missing") is almost always
wrong. Split chapters are usually derived from the NEWER master with heavy
reformatting: lists → tables, added `\displaystyle`, added 取等条件,
`\red\boxed` highlights. Block-level diffs report 100+ "missing" segments of
which ~70% are the same content in different LaTeX. Never merge on a raw
diff — verify every candidate.

## Workflow

1. **Find the true superset first.** Loose-normalize (NFKC; strip
   `\latexcmd`, whitespace, punctuation: `re.sub(r'[^\w\\]', '', s)`) and
   diff each master against the union of all chapters. If master A diffs to
   ~0, chapters were split from A; only the other master can hold unique
   content, and you can skip A-vs-B entirely.
2. **H1 → chapter map, with H2 overrides.** Splits often relocate
   subsections (`数列 > 微积分的应用/生成函数/Stolz` → `20.高等数学.md`,
   `导数 > 导数与高等数学` → same). Diff without the override and you
   manufacture false "missing" for content sitting in another chapter.
   Unmapped H1 (e.g. old's `平面几何` with no chapter) → report, ask whether
   to create the new chapter; don't silently drop it.
3. **Loose LINE-level compare, not block-level.** Blocks never align across
   reformats; lines usually do. Strip commands/whitespace/punctuation, exact-
   match lines against the target chapter, group consecutive unmatched lines
   (gap ≤ 2–3) into candidate segments with their heading path.
4. **Performance gate.** `difflib.SequenceMatcher` over all blocks × all
   chapter paragraphs blows past the 600s foreground cap (it did: 900s
   timeout). Build a char-bigram inverted index over chapter paragraphs,
   keep top-40 by shared-bigram ratio (> 0.15), run exact ratio only on
   those. 900s+ → 1.4s.
5. **Similarity-gate + human-review file.** Best ratio vs target-chapter
   paragraphs; ≥ ~0.55 ⇒ reworded duplicate, drop. Emit a review file
   (candidate text + best-match paragraph + ratio) and actually read it —
   expect the majority of gated candidates to be duplicates. Then spot-grep
   a sample of surviving "missing" claims; if spot-checks keep coming back
   "already present", tighten the gate before proceeding.
6. **Dead local images are not backfilled.** Masters may embed
   `![](foo.png)` for files absent from the vault (chapters already swapped
   them for CDN links). Skip image-only segments; note the skip.
7. **Preserve per-file line endings.** Adjacent chapter files often differ
   (CRLF vs LF). Detect per file; write back the same ending or every line
   shows changed in a later diff.
8. **Resume artifacts, then clean up.** Do analysis and writes in separate
   phases; persist candidates to JSON so the write phase can resume without
   redoing the diff. If interrupted before writes, report honestly:
   "analysis complete, N segments verified missing, not yet applied" — never
   claim done. Delete the `_*.py / _*.json / _*.txt` scaffolding once
   applied.

## Verification gate (before claiming done)

- Re-run the loose diff after writes: verified-missing count must drop to ~0
  for applied segments.
- Spot-open 2–3 edited chapters in the vault to confirm heading structure
  and rendering survived (tables, `$$` blocks, `\boxed`).
- Confirm no CRLF→LF mass change (`file` or byte count of `\r`).
