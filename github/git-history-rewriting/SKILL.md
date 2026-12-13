---
name: git-history-rewriting
description: "Remove files/dirs from all git history with filter-repo."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [Git, History, filter-repo, BFG, Security, Cleanup]
    related_skills: [github-repo-management, github-auth]
---

# Git History Rewriting

Remove files, directories, secrets, or patterns from **all** git history using `git-filter-repo` (preferred) or BFG Repo-Cleaner.

## When to Use

- User asks to remove a file/directory from git history
- Need to purge secrets, credentials, or large blobs from all commits
- Cleaning up accidentally committed build artifacts, caches, or data files

## Prerequisites

```bash
pip install git-filter-repo
git filter-repo --version
```

## 0. Diagnose Before Removing

When the user asks WHY a path is in the repo (often the prelude to removal):

```bash
# Which commit added it (earliest add)
git log --diff-filter=A --oneline -- <path> | tail -1
# What exactly landed
git show --stat <commit> -- <path>
# Is it covered by ignore rules?
git check-ignore -v <path>
```

Classify before acting: generated run output (logs, benchmark.tsv, run scripts, config snapshots — artifacts of a test/verification run) is safe to purge; anything that looks like source must be confirmed with the user first. Correlate artifact timestamps (e.g. log/cmd/ receipts) with the commit date to confirm the sweep-in happened during a verification run staged with `git add -A`.

Also confirm the path ever entered history before touching filter-repo:

```bash
git fetch origin                                    # remote-tracking refs must count toward --all
git log --all --oneline -- <path> | wc -l           # 0 = never committed
git rev-list --all --objects | grep -c ' <path>/'   # 0 = no object ever held it
git fsck --unreachable 2>/dev/null | grep commit    # content undone by reset/stash lives here
```

If the commit and object counts are 0, the path exists only on disk (usually gitignored run output) — filter-repo would rewrite every SHA as a no-op while changing nothing. Report "never entered history", offer to delete the directory from disk instead, and stop. If content survives only in unreachable commits (undoings of `git reset`/`git stash`), the only "history" left to purge is the unreachable set itself (`git reflog expire --expire=now --all && git gc --prune=now`) — confirm with the user first, since that also destroys saved stashes.

## 1. Backup First

filter-repo rewrites every commit SHA; a mistake is not undoable without a snapshot:

```bash
git bundle create /path/to/backup-$(date +%Y%m%d).bundle --all
```

Keep the bundle until the user confirms the result; tell them where it is.

## 2. Remove a Path from History

```bash
# Remove a directory from all commits
git filter-repo --path modules/old_module --invert-paths --force

# Remove a specific file
git filter-repo --path src/secret.env --invert-paths --force

# Remove by glob pattern
git filter-repo --path-glob '*.bak' --invert-paths --force

# Remove multiple paths
git filter-repo --path dir1/ --path dir2/file.txt --invert-paths --force
```

## 3. Strip Large Files

```bash
git filter-repo --strip-blobs-bigger-than 10M
git filter-repo --path data/ --invert-paths --strip-blobs-bigger-than 5M
```

## 4. Replace Text (e.g. secrets)

```bash
echo 'AKIA12345==>REDACTED_SECRET' > /tmp/expressions.txt
git filter-repo --replace-text /tmp/expressions.txt
```

## Post-Operation Checklist

After **every** filter-repo run:

```bash
# 1. Re-add remotes (filter-repo removes them by design)
git remote add origin git@github.com:OWNER/REPO.git

# 2. Verify the path is gone
git log --all --oneline -- path/removed    # should return empty

# 3. Confirm clean state
git status

# 4. Remove leftover empty directories the rewrite leaves behind (see P5)
find <path> -type d -empty -delete

# 5. Re-add the ignore rule so the artifact cannot be re-committed,
#    then commit it AFTER the rewrite (its own clean commit)
printf '\n<path>/\n' >> .gitignore && git add .gitignore && git commit -m "chore: gitignore <path>" 

# 6. Force-push (history diverged)
git push --force origin main

# 7. Verify the REMOTE, not just local state
git fetch origin && git log --oneline origin/main -1 && git log --all --oneline -- <path>  # empty
```

Also warn the user that all later commits got new SHAs (external references to old SHAs break), and that the hosting provider may retain unreachable objects until GC — contact support if the content was sensitive.

## Prevention

Accidental-artifact commits come from `git add -A` after test/verification runs whose output lands relative to the repo root. After any test run, `git status` before staging; prefer scoped `git add <paths>`. Make sure ignore rules cover every generated-output directory name a workflow can create at cwd (workflow output dirs like `fiberseq_analysis/` are often missing from .gitignore even when `output/`/`log/` are covered).

## Pitfalls

### P1: `already_ran` blocks non-interactive runs
`.git/filter-repo/already_ran` causes interactive Y/N prompt → `EOFError` in agents.
```bash
rm -f .git/filter-repo/already_ran
```

### P2: `origin` remote removed by design
filter-repo strips all remotes. Always re-add after.

### P3: Force-push required
`git push --force` needed. Coordinate with collaborators.

### P4: Shallow clones
filter-repo requires full history:
```bash
git fetch --unshallow
```

### P5: Empty directories survive the rewrite
filter-repo deletes tracked files but leaves empty dirs on disk. `git status` stays clean (empty dirs are invisible to git), so the clean-state check passes while junk remains — run `find <path> -type d -empty -delete` and confirm the top dir is actually gone.

### P6: Local verification is not remote verification
A successful `git push --force` call does not prove the remote state. Fetch back and check `origin/main` tip and `git log --all -- <path>` before claiming success.

## BFG Repo-Cleaner (Alternative)

```bash
java -jar bfg.jar --delete-files secret.env repo.git
java -jar bfg.jar --strip-blobs-bigger-than 10M repo.git
cd repo.git && git reflog expire --expire=now --all && git gc --prune=now --aggressive
```
BFG requires bare clone; filter-repo works on both.