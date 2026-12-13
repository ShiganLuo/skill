---
name: test-scripts-stay-out-of-repo
description: Use when writing test scripts. Keep them out of repos.
version: 1.0.0
author: hermes
license: MIT
metadata:
  hermes:
    tags: [testing, repo-cleanliness, user-preference]
    related_skills: [never-overwrite-user-files, safe-file-editing, partial-data-testing]
---

# Test scripts stay outside the repo

## When to Use

Whenever writing a test, verification, smoke, or parity-check script for a
project — even a throwaway one, even "just to verify my change".

## Rules

- NEVER create test/verification scripts inside a project repository: no
  `tests/`, `*_test.py`, `test_*.py`, or ad-hoc check scripts in any tracked
  or untracked location of the working tree.
- Write them to the scratch dir instead (`$BH_AGENT_WORKSPACE` /
  `~/.hermes/cache/scratch`), run them from there, and reference the repo via
  absolute paths (`sys.path.insert`, absolute file paths).
- Existing test files that predate this rule are the repo owner's; leave them
  alone unless asked.
- If a change seems to warrant a permanent test asset inside the repo, ASK
  first — whether to keep tests in-repo is the user's call, not the agent's.

## Why

The user keeps their repos free of agent-generated test scaffolding. 2026-11-27:
after a large refactor of workflow/Omics I added three `*_test.py` files under
`assests/test/`; the user had them deleted and ruled: "下次写测试脚本不要再仓库
里面写了" (next time, don't write test scripts in the repo).
