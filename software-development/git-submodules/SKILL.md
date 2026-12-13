---
name: git-submodules
description: Use when committing or pushing repos with submodules.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [git, submodules, push, workflow]
    related_skills: [github, code-conventions]
---

# Git submodule commit & push

## When to Use

When a repo's `git status` shows ` m <path>` (submodule working tree dirty)
and the user wants changes committed/pushed, or when a change spans a
submodule and its parent.

## Procedure

1. Inspect first: `git -C <sub> status --short`, `git -C <sub> log --oneline -2`,
   `git -C <sub> branch --show-current`, `git -C <sub> remote -v`. Classify the
   dirt (own change vs pre-existing) the same way as any edit.
2. Verify the submodule's changes compile/parse before committing — the
   parent's `git diff --name-only` never lists submodule-internal files, so
   repo-wide sweeps and their verification must descend into submodules
   explicitly (walk the filesystem).
3. Fix the submodule's git identity if commit fails with "作者身份未知":
   `git -C <sub> config user.name/user.email` copied from the parent repo
   (repo-local, no --global).
4. If the submodule is on detached HEAD (`git branch --show-current` empty)
   at the recorded commit: `git checkout -B main origin/main` (or the branch
   `git branch -r --contains HEAD` names), then commit.
5. Commit + push INSIDE each submodule first; then in the parent, `git add`
   the submodule paths (pointer bump), commit, push. Order matters: a parent
   pointer to an unpushed submodule commit dangles for everyone else.

## Pitfalls

- `git diff --stat` shows submodule rows as `0` changes when only the
  working tree is dirty — the real diffs live inside; never assume "no
  changes" from the parent's diff.
- One submodule commit per logical change; the parent pointer commit message
  should say what changed inside (it is the only visible summary).
