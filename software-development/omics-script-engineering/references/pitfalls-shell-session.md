# Shell 会话与迁移

Trigger: persistent shell failures after directory moves.

- A persistent shell session whose cwd was deleted (e.g. by a migration that
  moved the directory it sat in) fails EVERY subsequent command with a
  bare `cd: <gone path>: No such file or directory` at line 1, even for
  commands that never mention the path — the shell tries to restore its
  cwd per invocation. Re-anchor with an explicit `cd` to a live directory
  (or run through a fresh exec API) before diagnosing anything else.
