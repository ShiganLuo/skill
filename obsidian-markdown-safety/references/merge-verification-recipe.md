# Multi-note merge with zero-loss verification — recipe

Case it came from: 5 scattered notes in one vault folder (3165 + 776 + 146 + 7
+ 11 lines) merged into one 3816-line `git.md`, dedup audited, 0 content loss,
31 image embeds intact. Vault was NOT under git — backup first, always.

## Method

1. **Backup the whole folder** (`cp -r dir /tmp/.../backup_orig`) before anything.
2. **Read every source fully** before designing the target structure; classify
   every overlap as "duplicate → delete" vs "unique → relocate".
3. **Body = the largest note, copied verbatim** (zero hand-retyping — a
   3000-line rewrite from paged reads is how content gets lost). All other
   notes enter as insertions at content anchors.
4. **Extract by content anchors in a script**, never by transcription: each
   segment = `seg(src, start_marker, end_marker)` where markers are unique
   strings from the source; `assert count==1` for every insert anchor in the
   body. Multi-line anchors (`"#### 小结\n\n…"`) keep uniqueness cheap.
5. **Classify every source line** (≥12 chars after whitespace-strip) into:
   - HIT — found in output
   - EXPECTED-MISSING — in the declared deleted set (duplicates of body content)
   - ANOMALY — marked "moved" but absent in output
   Acceptance: **0 anomalies**, and a human reads the whole expected-missing
   list (75 lines in the case study; every one was a body duplicate).
6. **Structural checks**: fence state machine (toggle on ` ``` `; flag any
   `^#{2,6} ` heading *inside* a fence; flag unclosed fence at EOF) + per-segment
   fence count must be even + embed counts source-vs-output + final H2 outline
   review.

## Pitfalls (all hit in the case study)

- **NBSP / narrow space**: web/Windows-pasted notes contain U+00A0 and U+202F;
  `str.find("git status")` → -1 although the line visibly matches. Build the
  search as a regex: escape every non-space char, map each space to
  `[ \t\u00a0\u202f]+`. For verification, strip `\s` from both sides (Python
  `\s` already covers both code points). A failed find must never be reported
  as "content missing" before this is ruled out.
- **End marker ate the opening fence**: end marker `"```"` matched the first
  three backticks of ` ```sh ` → segment truncated mid-fence. Use
  `"cmd\n```"` as end markers; the even-count check caught it.
- **Even fence count ≠ correct pairing** — dropping one fence and adding a
  stray one elsewhere still totals even. Only the state machine catches it.
- **Heading rewrites during relocation** (renumbering `### 五、…` → `### …`,
  typo fix `submodel` → `submodule`): tolerate them in verification by stripping
  leading `#`/numbering on both sides before the substring search, and keep an
  explicit `SKIP_REWRITE` register so each intentional change is listed in the
  report for the user to challenge — never silently.
- **Line ranges drift, content anchors don't** — do not hardcode line numbers
  of a source you haven't re-read in this session.

## Acceptance checklist

- 0 anomalies; expected-missing list 100% reviewed line by line
- embed/fence counts match source totals; fence state machine clean
- final H2/H3 outline printed and eyeballed for hierarchy jumps
- backup path reported to the user along with the deleted-file list
