# Git 推送与多会话共享树

Trigger: git push, shared dirty tree, rollback requests, patch failures.

- The working tree routinely carries ANOTHER session's in-flight edits
  (node.py and subworkflow .smk are shared hot spots): never `git add -A`
  or `-u`, stage only the files you touched, and for a shared file stage
  only YOUR hunks (`git diff <file>`, keep your hunks, `git apply --cached`)
  — committing a concurrent session's half-done work breaks their
  verification and misattributes yours. Classify per HUNK by content
  (added lines naming your feature), build the filtered patch as the diff
  header plus your selected `@@` hunk bodies, and verify the split before
  EVERY commit: `git diff --cached --stat` carries exactly your lines
  while `git status --short` still shows theirs unstaged. Re-classify
  immediately before staging — concurrent sessions edit and commit files
  all session long, so a file that was clean at session start can carry
  foreign hunks by commit time (including inside regions you wrote: a
  sibling may reformat your committed paragraph), and a stale
  classification stages their newest work under your message.

- A patch that suddenly fails to match (or a file that no longer matches
  your model of it) usually means the USER hand-edited that file mid-task —
  often applying their own design decision (renamed output dirs, moved a
  gate, deleted a derivation). Treat their on-disk state as authoritative:
  re-read the region, adopt their naming/gating/structure, and complete the
  redesign around it — never re-apply your older version over theirs. Carry
  the adopted choices into docs, sibling files, and verification harnesses
  (registered paths must match rule outputs character-for-character).
  The inverse also bites: an old_string copied from your own LAST edit
  can fuzzy-match the user's NEWER on-disk state (a convention change
  applied under you mid-task), and the verbatim new_string then silently
  REVERTS their edit — after any patch whose matched context differs from
  what you last wrote, re-read the region and confirm their newer lines
  survived before moving on.

- The patch tool's fuzzy matching tolerates an old_string that differs from
  the file (`conda: "tool.yaml"` matching `conda: "../tool.yaml"`) and
  applies new_string VERBATIM — so an old_string copied from a sibling
  flavor of the same module (root `<tool>.smk` vs `<family>/<sub>/<sub>.smk`)
  silently rewrites relative paths you never meant to touch. Read the
  returned diff for unintended line changes and re-patch immediately;
  anchor old_string on lines UNIQUE to the target rule (its output/log
  paths), not on boilerplate shared with the sibling file. When the same
  mechanical edit touches many sites in one file, a scripted replace with a
  per-anchor occurrence-count assert (apply in memory, write once) beats N
  sequential patch round-trips — and it fails atomically on the first bad
  anchor instead of leaving the file half-edited; watch replacement
  direction, an inverted old/new pair silently drops and duplicates lines.
  A scripted replace is also the ONLY sane tool for cross-file sweeps (the
  same directory rename landing in ~25 smk/json/md files): loop with
  count-asserted `str.replace` per file (assert EACH replacement independently — an earlier step can consume the text a later one targets and the stale replace silently no-ops), then verify with a repo-wide grep
  that zero occurrences of the old token remain. A scripted replace that
  captures an indent group must reopen the replacement with that indent —
  one that opens with the statement de-indents every site; and never gate
  .smk edits with py_compile (not Python; gate is snakemake -n). The patch
  tool also normalizes the replacement's leading whitespace to the matched
  block's — an indentation-only change silently does nothing (and mixed
  tabs/spaces survive as an IndentationError); fix indentation with a
  scripted line rewrite that asserts the target line count, then
  py_compile before moving on.

- When the user orders a rollback to a specific earlier state ("退回到 X
  的那个版本"), identify the boundary commit and `git revert --no-edit` ONLY
  the commits that own the rejected design — unrelated feature commits
  that landed between the boundary and HEAD stay untouched, and shared
  history is never rewritten. Verify the reverted tree against the boundary
  for the affected concern (grep the rejected token is gone, the restored
  shape is back), re-parse touched files, and push the revert commits like
  any other change.

- Pushing the Omics repo: `git@github.com: Permission denied (publickey)`
  with a key that verifiably works means the key FILE has a non-default
  name — ssh only auto-offers `id_rsa`/`id_ed25519` etc. Confirm with
  `ssh -i ~/.ssh/<name> -T git@github.com -o IdentitiesOnly=yes`
  succeeding where bare `ssh -T` fails, then add a `Host github.com /
  IdentityFile ~/.ssh/<name> / IdentitiesOnly yes` entry to
  `~/.ssh/config` once — git inherits it.

- "推送所有修改" means ALL dirty files, not just this session's edits:
  the tree routinely carries the user's own uncommitted work alongside
  yours,  and they expect it all in the push. NEVER carve the push into
  "mine" vs "not mine" (scope follows the wording: 「推送你自己修改的」 is
  selective hunk staging per the first bullet; 「推送所有修改」 is
  everything here). Before committing, `git status --porcelain` +
  `git diff` every dirty file, group into logical commits, review each
  diff — FOREIGN code rides along only after the same smoke check your own
  changes get (parse/list-rules for .smk, py_compile for .py, even for
  whitespace-only edits), and a deletion commit claiming the content
  「已并入 X」 must first grep X for a distinctive phrase from the deleted
  file, else the claim is false history — report the push range after; when the user gates the push on tests
  (「测试成功后推送」) run `run.py --test all` to green FIRST and confirm
  failure-exempting test judges fail CLOSED on unexpected errors. Never
  drop or stash the user's dirty state to push a clean tree. A concurrent
  session may commit the shared tree mid-task and sweep YOUR in-flight
  work into its commit — content intact is landed: re-derive pre-edit
  baselines from `git show HEAD:<file>`, commit your validated batch
  atomically. Another session's in-flight dirty files are not yours to
  stall over: one `git diff` shows whether their edits touch YOUR anchors;
  if not, proceed and note theirs at the end.

## 补充(自 git-multi-session.md 合并)

- The write guard refuses overwriting a file a sibling session modified
  after your last read (`stale_write_blocked`). Recovery: a fresh FULL
  `read_file` (a paginated offset/limit read does not satisfy the guard)
  then rewrite — but first diff your draft's assumptions against what the
  sibling changed (CLI shapes, config keys, defaults) and MERGE their
  choices in; a draft written against the older state pasted wholesale
  silently reverts their work. When a sibling's edits change an interface
  YOUR files consume (they rewrote the run block's CLI token shape while
  you own the engine), don't race the file: confirm scope division with
  the user, then make your side accept BOTH the shape the sibling emits
  and every legacy invocation shape (normalize multi-value vs
  comma-separated at parse; verify with one run per shape).

- NEVER `git stash` on this shared tree to back out one edit — the stash
  takes the WHOLE working tree, silently sweeping every session's
  in-flight work, and `git stash drop` then destroys it all while git
  log shows nothing. If you must back out an edit, do it surgically
  (patch the file back, or `git checkout -- <one file>` after confirming
  the file's dirty state is YOURS alone). If a stash was already dropped
  and work vanished: the content often survives in git's unreachable
  objects — `git fsck` lists dangling commits (a dropped stash is a
  merge-shaped `WIP on main` commit), `git show <sha>:<path>` extracts
  the lost file, and the reflog bounds the search window.
- A concurrent session may commit the shared tree mid-task and sweep YOUR
  in-flight work into its commit — content intact is landed, not lost:
  re-derive any pre-edit baselines from `git show HEAD:<file>` instead of
  trusting the old working-tree state, and commit your own validated batch
  atomically (one commit, after the gates) so later sweeps cannot split it.
- The converse: another session's in-flight dirty files are NOT yours to
  commit, preserve, or stall over mid-task — one `git diff` check shows
  whether their edits touch YOUR anchors; if they don't, proceed on your
  files and note theirs at the end (an unasked mid-task wip commit of
  someone else's work reads as interference), and never let collision
  anxiety about files nobody is touching stall a known-shape change.
- Back out broken one-off helpers rather than keeping compat wrappers when
  nothing else imports them - grep the repo for the old symbol name first to
  confirm.
- When node.py's registered outfiles DISAGREE with the subworkflow smk's
  module-config outdir (module writes `{outdir}/variation/...` while
  node.py still registers `{outdir}/mutation/...`), check `git status` +
  `git diff` on the smk FIRST: a dirty smk with renamed outdir segments
  is the user's in-flight layout unification and the SMK is
  authoritative — re-align node.py registration to the smk's paths in
  the same change (each drifted entry registers a target no rule can
  produce). While re-aligning, translate the removed smk gates into
  registration guards (e.g. register the spectrum output only
  `if designPairs:`), so gating semantics move to node.py rather than
  disappearing.
- The git INDEX is shared too: another session may leave STAGED changes
  in it (e.g. `git rm` of a file mid-refactor). A plain `git commit` sweeps
  every staged change into YOUR commit under YOUR message — even when you
  `git add`ed only your own file. Commit with an explicit pathspec
  (`git commit -m ... -- <your paths>`) and check `git diff --cached --stat`
  first; if a foreign staged change already rode along, `git reset --soft
  HEAD~1` then recommit with the pathspec restores the other session's
  staged state exactly.
