# Shell 会话与迁移

Trigger: persistent shell failures after directory moves.

- `pkill -f <pattern>` matches the operator's OWN shell — the pattern is
  part of the command line that runs the pkill — and SIGTERMs your
  session before the kill output returns. Enumerate with
  `ps -eo pid,cmd | grep '[p]attern'` (the bracket defeats self-match)
  and kill by explicit PID; after any kill sweep, re-check liveness with
  the same bracket form (a bare `pgrep -f` count also self-matches).

- A persistent shell session whose cwd was deleted (e.g. by a migration
  that moved the directory it sat in) fails EVERY subsequent command with a
  bare `cd: <gone path>: No such file or directory` at line 1, even for
  commands that never mention the path — the shell tries to restore its
  cwd per invocation. Re-anchor with an explicit `cd` to a live directory
  (or run through a fresh exec API) before diagnosing anything else.
