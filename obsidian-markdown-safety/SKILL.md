---
name: obsidian-markdown-safety
description: Editing Obsidian notes. Keep frontmatter and links intact.
---

# Obsidian Markdown Safety

Obsidian Markdown is a **superset** of plain Markdown. A note can render fine in
preview yet be structurally broken (dead links, unparseable frontmatter, lost
callouts). This skill is about *not silently corrupting* a vault note during any
edit — content placement and tone live in `wiki-note-editing`.

**Trigger:** editing/patching `.md` in an Obsidian vault, batch-clean or
normalize pass, full-note rewrite, or any regex run over note content.

## The four constructs that break silently

| Construct | Syntax | Damage vector |
|---|---|---|
| Frontmatter | leading `---` … `---` YAML | LLM "tidies" it → invalid YAML → whole note unparseable to Dataview/properties |
| Wikilink | `[[Note]]`, `[[Note\|alias]]`, `[[Note#H2]]` | regex rewrites target or converts to `[text](url)` → dead graph edge |
| Callout | `> [!note]` / `> [!warning]+` on first line of a `>` block | blockquote regex treats it as plain quote → styling + fold lost |
| Code fence | ` ```lang ` … ` ``` ` | merge/splice that drops one fence line flips the rest of the note into a code block; even fence *count* ≠ correct pairing |

## Rules

1. **Classify first.** Has frontmatter, `[[…]]`, or `> [!…]`? If yes, all rules
   below are mandatory. Plain project README → normal Markdown rules.
2. **Never unguarded-regex a vault note.** List the Obsidian constructs present,
   then exclude them from the pattern. "Strip stray `>`" eats callouts;
   "normalize `[[x|y]]` to `[x](y)`" breaks the graph.
3. **Frontmatter: leave verbatim unless the edit is *about* it.** When editing,
   keep YAML valid — quote values containing `:`, `#`, or CJK.
4. **`[[…]]` in frontmatter is still a live link.** A `related:` list of
   wikilinks is not inert metadata; skip it and you leave dead links.
5. **Dataview / Templater blocks are not prose.** Query syntax looks
   reformattable. Leave byte-for-byte.
6. **Validate before "done."** Structural (YAML parses, wikilink targets resolve
   (incl. same-file `[[#Heading]]` anchors: strip `\s` from the heading text and
   the anchor text and compare — any mismatch is a dead anchor),
   no orphan `[[`, fences paired — even count is NOT enough: run a toggle state
   machine over ` ``` ` lines and flag any `## `-level heading appearing *inside*
   a fence) **then** Obsidian's own importer as ground truth. Preview is
   not validation — Obsidian's UI is forgiving where its importer is strict.
7. **Corruption → restore, don't re-patch.** Git history or vault backup beats
   reconstructing a mangled frontmatter block by hand.
8. **Whitespace in this vault is not always ASCII.** Notes pasted from web pages
   / Windows clipboards carry U+00A0 (NBSP) and U+202F (narrow no-break space);
   `text.find("git status")` returns -1 while the line visibly matches, and the
   failure looks like "content is missing". To locate an anchor, compile the
   needle as a regex with `[ \t  ]+` (space, tab, NBSP, narrow
   space) in place of every space; to
   verify presence, strip all `\s` from both sides first (Python's `\s` already
   covers NBSP/202F).

## Evidence

Corruption reproduction recipes — the `apiKey:` redaction frontmatter break
(byte-detect via `ord()`, repair by rebuilding the literal through string
concatenation) and the NBSP/U+202F anchor-find — are in
`references/vault-corruption-recipes.md`.

Multi-note merge / dedup with zero content loss (content-anchor extraction,
moved-vs-deleted line classification, the fence state machine, the flexible-
whitespace find) is step-by-step in `references/merge-verification-recipe.md`.

Normalization with char-level edits (typos, renumbering): verify via declared-
transform exact equality (`orig_t` method) — plus the knowledge-note heading-
skeleton rebuild variant — in `references/declared-transform-verification.md`.

Zhihu paste formula-triplication (every math rendered as rendered+LaTeX+
rendered with ZWSP tails): repair via the generic-anchor + placeholder pipeline
— `references/zhihu-formula-triplication.md`.

Attachment attribution & Assets→`_Attachments` migration (same-name copy
disambiguation before moving images, single-pass link tokenization, explicit-
path link rewrite) is in `references/attachment-attribution-and-move.md`.

## Related

- `wiki-note-editing` — content placement + tone in the same vault (user-owned).
- `obsidian-callout-normalization` — MkDocs `!!!`/`???` → Obsidian `> [!type]`.
- `safe-file-editing` — tool-level write/patch selection (user-owned); this
  skill adds Obsidian-specific constructs on top.
- `vault-structure-reorganization` — folder/MOC reorg, not per-note syntax.
