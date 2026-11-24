---
name: academic-paper-translation
description: "Use when translating academic literature/papers (每次翻译学术文献默认触发). Translate PDFs to Chinese markdown for Obsidian under 8 mandatory rules. Also: generate Chinese academic theses as .docx."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [PDF, Translation, Academic, Obsidian, Zotero, Literature-Review]
    related_skills: [ocr-and-documents, pdf, obsidian, bioinformatics-wiki]
---

# Academic Paper Translation (English → Chinese)

Translate academic PDF papers into structured Chinese markdown notes, typically appended to existing Obsidian notes with YAML frontmatter.

## 翻译要求（MANDATORY，用户原文，每次翻译学术文献默认触发）

八条规则必须全部遵守：

1. 完整翻译该文献摘要、引言、结果、讨论、方法部分内容
2. 保留文中所有对图片（Figure）、子图（Fig. 1a、Fig. 2b 等）的交叉引用，并在译文中保持原有编号和引用格式。
3. 缩写不翻译
4. 输出格式使用 Markdown，公式采用 LaTeX 语法，行内公式用 `$` 包裹，非行内公式用 `$$` 包裹，不要有多余 $。
5. Markdown 标题从三级标题（`###`）作为最高级标题开始。
6. 所有段落之间留一空行以保证排版清晰。
7. 不允许额外添加链接导致排版问题
8. 保留文献交叉引用，并在译文中保持原有编号和引用格式。

## Workflow

### Step 1: Read existing target file

The target markdown file usually already has YAML frontmatter. Read it first:

```
cat "<target_path>"
```

### Step 2: Extract PDF text

Use `terminal` or `execute_code` to extract:

```python
import pymupdf
doc = pymupdf.open('<pdf_path>')
out = []
for i in range(len(doc)):
    out.append(f'--- PAGE {i+1} ---')
    out.append(doc[i].get_text())
# Save to temp file
with open('/tmp/<name>_raw.txt', 'w') as f:
    f.write('\n'.join(out))
```

For large PDFs (>10 pages), save to temp file and read in chunks via `read_file`. Use `read_file` with offset/limit pagination to page through the extracted text.

### Step 3: Translate section by section

Parse the extracted text to identify paper structure:
- Title, authors, affiliations
- Abstract / Summary
- Introduction
- Results (with subsections)
- Discussion
- Methods
- References (usually just note count, don't translate)

Then translate each section following the 8 formatting rules above.

### Step 4: Write the complete file

**CRITICAL**: The target file has existing frontmatter. You MUST:
1. Read the existing content first
2. Use `write_file` to write the COMPLETE file (existing frontmatter + new translation)

Do NOT use heredoc append (`cat >> ... << 'EOF'`) — it can timeout on large content.
Do NOT use `patch` to append — it's fragile for large additions.
Do NOT use `terminal` with `python3 -c "..."` for large translations — it can timeout or get BLOCKED.

The best approach is `execute_code` with **raw Python file I/O** (NOT `hermes_tools.read_file` — see pitfall 14):

```python
target = '<target_path>'
existing = open(target, encoding='utf-8').read()   # raw open() — no line prefixes
translation = '...'  # full translated content (or open() a temp .md written by the write_file tool)
open(target, 'w', encoding='utf-8').write(existing.rstrip() + '\n\n' + translation)
```

This avoids terminal timeouts entirely — `execute_code` runs with a 5-minute timeout and 50KB stdout cap, which is sufficient for any single paper translation. `hermes_tools.write_file` writes clean content and is safe; only `hermes_tools.read_file` is unsafe for concatenate-then-write.

### Step 5: Verify

```bash
# Check line count, heading levels, Figure references, abbreviations preserved
wc -l "<target_path>"
grep -n "^#" "<target_path>"
grep -c "Fig\.\|Figure" "<target_path>"
```

## Zotero Storage Paths

User's Zotero PDFs are typically at:
`~/Zotero/storage/<HASH>/<Author et al. - Year - Title>.md`

Target Obsidian notes are at:
`~/Work/<USER>/work/笔记/Wiki/文献阅读笔记/文献/<@citationKey>.md`

## Translation Quality Notes

- Preserve technical precision — don't oversimplify domain terminology
- For genomics/bioinformatics terms, keep English in parentheses on first use if helpful
- Method sections: translate procedures faithfully but keep reagent names, concentrations, and catalog numbers in English
- Figure legends: translate the narrative but keep axis labels, abbreviations, and statistical annotations as-is

## Chinese Thesis Docx Generation

For generating Chinese academic theses (硕士/博士论文) as .docx files, see [references/chinese-thesis-docx.md](references/chinese-thesis-docx.md). Key: use direct python-docx script, not the JSON spec approach from the `docx` skill — the JSON approach breaks with large Chinese text containing special characters.

## Pitfalls

1. **Terminal timeout**: `terminal` commands with large Python -c strings (especially embedding full translations) can timeout or get BLOCKED. Use `execute_code` for the read+write step (5-minute timeout, handles large content) — but read files with raw `open()`, not `hermes_tools.read_file` (pitfall 14).
2. **Heredoc timeout**: Large heredocs in `terminal` can timeout. Always use `write_file` instead.
3. **Heading level**: User explicitly wants `###` as max level. The existing note may have `## 主要内容` — do NOT change existing headings, only ensure new translation starts at `###`.
4. **Frontmatter preservation**: NEVER overwrite or modify the YAML frontmatter. Read it, keep it, append after it.
5. **Read-before-write**: When the file already exists, MUST read it before writing. `write_file` overwrites everything.
6. **PDF text extraction noise**: Academic PDFs have page headers/footers (journal name, page numbers, copyright). Strip these during translation — don't translate them.
7. **Formula rendering**: Check that `$` and `$$` are properly paired. Inline math like `$\alpha = \beta = 10$` not `$\alpha$ = $\beta$ = 10.
8. **Table translation**: When translating tables, preserve the original structure. Use markdown tables for simple data. Keep numeric data, p-values, and statistical annotations in their original form. Translate only the row/column headers and descriptive text.
9. **Long papers**: For papers >10 pages, the full translation of all sections (abstract through methods) can be very large. Write the entire translation in one `execute_code` call — do NOT split across multiple terminal calls.
10. **Wrong SQL in `_translation_progress.md` examples**: The example `WHERE itemData.fieldID = 64` is broken in user's actual Zotero DB — returns no citekey rows. The verified-working query binds citekey as a parameter against `itemDataValues.value` directly:
    ```python
    cur.execute("""
        SELECT id.itemID, ia.parentItemID, ia.path
        FROM itemData id
        JOIN itemDataValues v ON id.valueID = v.valueID
        JOIN itemAttachments ia ON ia.parentItemID = id.itemID
        WHERE v.value = ? AND ia.path LIKE '%.pdf'
    """, (citekey,))
    ```
    When delegating PDF lookup to a subagent, **always tell it the working query upfront** — never make it rediscover the workaround.
11. **Concurrent subagent dispatch >2 → silent partial failure**: `delegate_task` with 4 concurrent leaf subagents each running 5 papers caused 18/20 papers to silently fail — only 2 of 20 PDFs produced output files. The subagents reported `dispatched` status and then the orchestrator received no completion messages (only the first subagent timed out at 420s). The remaining files were never written and no error surfaced.
    - **Limit concurrent subagents to 2**, each with ≤3 papers
    - **Always re-stat files in the orchestrator after subagents finish** — subagent self-reports are not trustworthy for file existence (they may claim "all done" while some files are missing)
    - **Verify on disk before claiming batch complete**: glob the target dir after each batch, check `os.path.getsize(p) > 5_000` per file, only then dispatch the next batch
12. **Progress file mutation timing**: Subagents must `write_file` each translated note first, then `stat` verify, and only after ALL papers in their batch are confirmed on disk, append to `_translation_progress.md` once at the end. Per-paper progress-line edits invite race conditions when multiple subagents share the same progress file.
13. **`_translation_progress.md` is NOT a reliable source of truth for current progress**. Its header counts ("已完成 (N 篇)", "待翻译 M 篇") and `[x] @citekey` markers lag reality by hundreds of papers because (a) subagents may write the .md but fail to append the progress line, (b) human manual edits to Obsidian skip the progress file entirely, (c) earlier sessions left stale section headers. Real progress is **derived**, not read. The canonical formula:
    - **Total corpus** = unique citekeys in `My Library.bib` (`grep -E '^@\w+\{' ... | sed -E 's/^@\w+\{//; s/,$//'`)
    - **Actually translated** = `@citekey.md` files present in Obsidian notes dir (`ls @*.md`)
    - **Genuinely remaining** = `comm -23 <bib_keys> <obsidian_keys>` — typically 0-10 citekeys once a corpus is "done"
    - **Orphan notes** = `comm -13 <obsidian_keys> <bib_keys>` — citekey was renamed (a→b suffix), deleted, or never existed; flag for cleanup, don't translate
    - The script [scripts/translation-status.sh](scripts/translation-status.sh) computes all three numbers in one shot. Run it before answering any "what's the translation progress?" question.

14. **`hermes_tools.read_file` corrupts concatenate-then-write** (2026-11 verified on `@wangRoleGranulosaCells2025.md`): its `content` field carries `N|` line-number prefixes (same display format as the `read_file` tool). Reading the existing note with it, appending the translation, and writing back produced a file where every line was `N|text` — frontmatter no longer parsed (`txt.startswith('---')` returned False) and headings were unfindable (`1|1|---` double prefixes). Detection: `sum(1 for l in lines if re.match(r'^\d+\|', l)) > 0`. Repair: rebuild via raw `open()` with the frontmatter reconstructed byte-exact, then re-verify headings, `$` pairing, figure-ref counts. Rule: inside `execute_code`, use built-in `open()` for any file you will read-and-write-back; `hermes_tools.write_file` alone is safe.

15. **Delegating translation to leaf subagents fails on 90s non-streaming backends** (2026-11 verified, 3/3 batches failed, zero output): the delegation harness calls the model non-streaming with a 90s threshold; a subagent turn that generates a big translation (write_file with multi-KB content, or a long final answer) times out 3× and dies, and subagents burn their iteration budget (~13–18 calls) exploring the source before writing anything. Fix: translate orchestrator-side (main conversation streams, no 90s cap), in `write_file` slices of ≤2,500 chars to `/tmp/salinas_parts/mNN_XX.md`, then concatenate with raw `open()` and append to the note. Pre-clean the source first: strip page headers/figure-internal junk (runs of <25 words), relocate column-interleaved blocks (pymupdf extraction of 2-column Nature PDFs is out-of-order — sentences cut at block boundaries must be rejoined), and extract figure legends into their own file so prose reads coherently. `read_file` truncates long lines at ~2,000 chars — for pre-cleaned single-line paragraphs, fetch missing middles via `execute_code` printing `line[1900:]`.

## Verification Contract (Orchestrator-Side)

After each batch of subagents reports completion, the orchestrator MUST verify on disk before claiming success to the user:

```python
import os
notes_dir = '/home/<USER>/Work/<USER>/work/笔记/Wiki/文献阅读笔记/文献/'
for ck in batch:
    p = os.path.join(notes_dir, f'@{ck}.md')
    assert os.path.exists(p), f'missing: {ck}'
    assert os.path.getsize(p) > 5000, f'too small ({os.path.getsize(p)} B): {ck}'
    with open(p) as f:
        head = f.read(200)
    assert head.startswith('---'), f'no frontmatter: {ck}'
    assert '### 摘要' in head, f'no summary heading: {ck}'
```

If verification fails for any paper, redispatch that specific citekey as a single-paper task (not a batch) — do not retry the whole batch.

## Templates

For the working PDF-lookup SQL and the progress-file schema, see [references/zotero-pdf-lookup.md](references/zotero-pdf-lookup.md).
