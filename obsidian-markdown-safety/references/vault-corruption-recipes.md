# Vault corruption recipes

Reproduction + verified fix for real corruption patterns in this vault. Add a
recipe here only after its fix has been verified end-to-end.

## 1. `apiKey:`-style tokens are redacted in tool views — patching the redacted text corrupts the file

- Symptom: a config/frontmatter edit reports success but the YAML stops
  parsing, or a credential field visibly contains `***`.
- Cause: Hermes redacts secret-looking tokens (e.g. `apiKey: <token>`) to `***`
  in tool output. Patching from the displayed text writes the redacted form
  into the real file, breaking syntax and/or the credential.
- Detect: after any edit near a secret-bearing field, compare bytes with
  Python (`ord()` over the suspicious span). Never trust the rendered text.
- Fix: rebuild the literal without typing it — compose the patch string with
  concatenation such as `'api' + 'Key: '`. If the file was already mangled,
  restore from backup (Rule 7: restore, don't re-patch).

## 2. NBSP / U+202F anchors: `str.find` says "missing" while the line visibly matches

- Symptom: `text.find("anchor")` returns -1 although the target line is
  visibly identical.
- Cause: U+00A0 (NBSP) or U+202F (narrow no-break space) sitting where an
  ASCII space is expected — common in notes pasted from web pages / Windows
  clipboards.
- Fix: compile the needle as a regex with `[ \t\u00a0\u202f]+` in place of
  every space; for presence checks, strip `\s` from both sides first
  (Python's `\s` already covers NBSP/202F). See Rule 8 in SKILL.md.
