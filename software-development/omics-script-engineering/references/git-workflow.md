# Git Workflow on the Omics Repo

Moved out of SKILL.md Pitfalls (depth needed only when pushing or
rewriting history). The always-on rule stays in SKILL.md: stage only
files you touched, never `git add -A` on a tree that carries another
session's edits.

## Pushing

- `git push` or `ssh -T git@github.com` HANGING with no output (while curl
  to the internet works) is the campus gateway dropping outbound port 22,
  not an auth problem. Route GitHub SSH over port 443: add `HostName
  ssh.github.com` and `Port 443` to the `Host github.com` entry in
  `~/.ssh/config` (per-option first-match lets this compose with an existing
  `IdentityFile` block). Verify `ssh -T git@github.com` prints the
  authenticated banner, then push over the unchanged remote.
- `git@github.com: Permission denied (publickey)` with a key that
  verifiably works means the key FILE has a non-default name — ssh only
  auto-offers `id_rsa`/`id_ed25519` etc., never `~/.ssh/github`. Confirm
  with `ssh -i ~/.ssh/<name> -T git@github.com -o IdentitiesOnly=yes`
  succeeding where bare `ssh -T` fails, then add a
  `Host github.com / IdentityFile ~/.ssh/<name> / IdentitiesOnly yes`
  entry to `~/.ssh/config` once — git inherits it and pushes work from
  then on.
- "推送所有修改" means ALL dirty files, not just this session's edits:
  the tree routinely carries the user's own uncommitted work (run.sh
  example flips, module fixes) alongside yours, and they expect it all in
  the push. Before committing, `git status --porcelain` + `git diff` every
  dirty file, group into logical commits (session's changes separate from
  the user's pre-existing ones, each with an accurate message), review
  the second commit's diff before committing it — including identifier
  definition-vs-use consistency (their in-flight edits can carry a
  runtime-breaking typo such as `params.index_prefi` for
  `params.index_prefix`; fix it in the same commit and note it in the
  message) — and report the push range (`<old>..<new> main`) after.
  When a pre-existing dirty edit lands in a file YOUR change also touches
  (a parallel workstream's registration block inside node.py), either
  commit it separately if the hunks separate cleanly, or commit together
  and say so in the message — never present a mixed commit as purely
  yours. The failure mode to avoid is withholding THEIR files on the
  assumption they are not meant for the push: ask once only when a file
  is unambiguous session debris, otherwise include it — being asked
  "你是听不懂所有修改吗" after excluding their doc cleanup means the
  exclusion, not the inclusion, was the error.
  Never silently drop or stash the user's dirty state to push a clean
  tree. A concurrent session may commit the shared tree mid-task and
  sweep YOUR in-flight work into its commit — content intact is landed,
  not lost: re-derive any pre-edit baselines from
  `git show HEAD:<file>` instead of trusting the old working-tree state,
  and commit your own validated batch atomically (one commit, after the
  gates) so later sweeps cannot split it. The converse: another session's
  in-flight dirty files are NOT yours to commit, preserve, or stall over
  mid-task — one `git diff` check shows whether their edits touch YOUR
  anchors; if they don't, proceed on your files and note theirs at the
  end (an unasked mid-task wip commit of someone else's work reads as
  interference), and never let collision anxiety about files nobody is
  touching stall a known-shape change.
- Mid-task `git checkout -- <file>` to revert your own bad edit wipes
  every OTHER uncommitted change in that file too. Restore surgically
  (revert just the bad hunk, or diff against a pre-edit copy), and after
  ANY whole-file checkout re-audit `git diff` for in-flight work you
  expected to still be there — a checkout once silently reverted a
  separate registration block that then missed its commit and only
  surfaced much later as a phantom DAG bug.

- `git commit -F - <<'MSG' ... MSG && git push` in ONE command silently
  does half the job: bash honors only a BARE heredoc terminator line, so
  `MSG && ...` is swallowed into the message body (a stray `MSG && git
  push origin main` line lands in the commit) and the chained push never
  runs. Put the terminator alone on its own line and run `git push` as a
  separate command; after any `--amend`, check
  `git log -1 --format=%B | tail` for stray tail lines before pushing.

## Recovering dropped-stash / lost working-tree work

- NEVER `git stash drop` (or `stash` at all) on the shared tree to
  "undo my own refactor": a stash captures the ENTIRE dirty tree,
  including work you forgot was uncommitted and files other sessions
  changed after your last look — dropping it silently reverts days of
  work while the terminal reports success. To discard YOUR change in a
  shared tree, revert hunks (`git checkout -p` / targeted patch), not the
  whole stash. Filter-repo's stash step (above) is the only sanctioned
  stash, and it pops immediately.
- If a stash was already dropped: the commit is NOT gone until GC.
  Recover by: `git fsck` (or `--lost-found`) → the stash's dangling
  commit is a MERGE commit whose subject starts `WIP on <branch>: ...`
  (ignore `index on ...` siblings) → read any file out with
  `git show <dangling>:<path> > <path>`, or restore the whole snapshot
  with `git stash apply <dangling>`. Then re-verify each recovered file
  compiles and still matches what the session claims it contains.
- After ANY stash/checkout/reset event mid-session, re-grep the working
tree for the key symbols of edits you believe are in place before
building on them or telling the user they exist — session memory says
"implemented", but the file on disk may have been reverted by the
event; a 2-second `grep -n '<def new_function>' <file>` catches the
regression before it ships as a false "done". Corollary: after a
WHOLE-TREE stash+drop, `git status` clean is not "nothing lost" — the
drop reverted EVERY uncommitted file, including edits made AFTER your
last mental snapshot; run the re-grep across ALL files the session
touched, and diff `HEAD` against the dangling commit (`git fsck` →
`git show <dangling> --stat`) to enumerate exactly what vanished before
rebuilding. The drop terminal output stays silent about scope: a
"success" message carries no list of the reverted files.
- Verify a commit contains the files its message claims BEFORE pushing:
  `git show <commit> --stat | grep <path>`. A message saying "node.py
  registers X in all 11" while the commit carries no node.py hunk is a
  silent no-op for the advertised feature; the gap is invisible until
  the feature fails to appear in a DAG.
- 「抛弃 X」 scopes to the NAMED artifact only — rules, scripts, and
  wiring are never deleted alongside it unless separately named
  ("永远不要删除rule"). When an env yaml referenced by a rule's
  `conda:`/`sif()` is gone but the rule stays, repoint the directives
  to the env the config `env` map already assigns that rule (probe the
  mapped SIF for the rule's imports first) — deleting the rule to
  "clean up" the broken reference inverts the fix.

## Purging a path from ALL history (git-filter-repo)

Setup: `pip install --user git-filter-repo` (provides
`~/.local/bin/git-filter-repo`). Order matters:

1. Stash dirty files (filter-repo refuses a dirty tree; it also rewrites
   the stash, which pops cleanly afterwards).
2. Push a backup branch (`git push origin main:refs/heads/backup-…` and
   `git branch backup-…`) — the rewrite rewrites every commit hash.
3. `git filter-repo --path <dir>/ --invert-paths --force` (note the
   trailing slash to drop the directory itself).
4. Verify the rewrite: `git log --all --oneline -- '<dir>/*'` empty,
   `git ls-files` count sane, touched-workflow test suite green.
5. filter-repo REMOVES the origin remote — `git remote add origin <url>`
   again, then `git push --force origin main`.
6. Clean traces: delete the backup branch on the remote AND locally, but
   first check EVERY other remote branch for the path
   (`git ls-tree -r --name-only origin/<b> | grep <dir>`) — an untouched
   branch means the purge is incomplete; only branches that never carried
   the path may stay. Then `git fetch --prune`, and finally
   `git reflog expire --expire=now --all && git gc --prune=now
   --aggressive` to drop the old objects locally.
7. Report the caveat: pre-rewrite clones need `git pull --rebase` or a
   fresh clone; server-side dangling objects clear on the host's GC.
