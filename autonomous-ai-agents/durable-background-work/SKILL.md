---
name: durable-background-work
description: Use when work must outlive the session. Stage workers.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [orchestration, background, delegation, batch, persistence]
    related_skills: [hermes-agent, claude-code, codex, opencode]
---

# Durable Background Work

## When to Use

- The user is leaving/disconnecting and named work must still run after
  they are gone (batch file generation, long builds, big downloads).
- The work must survive BOTH session end and host process exit.
- Not for quick in-session subtasks (delegate_task) or purely scheduled
  recurring jobs (cronjob) — see the mechanism table.

Two hard requirements shape everything below: the mechanism must survive
the host process exiting, and unattended execution must not stall on
anything a human normally answers.

## Procedure

1. Commit and push all outstanding repo work FIRST — unattended workers
   then only ADD files into a clean tree, and a dead run cannot strand
   uncommitted state.
2. Build the task list programmatically and split it into N balanced
   groups. Write one SELF-CONTAINED prompt file per group (workers start
   fresh sessions with zero chat context): absolute paths, the spec/norm
   file to read first, an exemplar to match, hard constraints (which
   files may be created; NEVER run git — commit centrally after workers
   finish), and the final-report format (one line per artifact).
3. Launch one detached worker per group:

       setsid --fork sh -c 'cd <repo> && exec hermes chat --oneshot -Q \
         --yolo --max-turns N --run-budget SEC --query-file <prompt>' > <log> 2>&1

   `--query-file` keeps arbitrary prompt text out of shell quoting;
   `--yolo` is mandatory (no human sits inside a worker to approve file
   writes). The terminal tool rejects `&` in foreground commands — use
   `background=true` or `setsid --fork`, which returns immediately.
4. Verify before promising: `pgrep -af '<pattern>'`, log files exist and
   grow, then count deliverables against the group lists. If the session
   ends before verification, report the launch as UNVERIFIED.
5. If the launch itself is approval-gated and no user is present, it
   will NOT run. Pre-stage prompts + logs and hand the user ONE launcher
   line; never re-attempt the launch through a different tool to dodge
   the gate.

## Mechanism choice

| Mechanism | Survives session end | Survives host exit (CLI disconnect) | Use for |
|---|---|---|---|
| delegate_task background child | no | no | minutes-long subtasks with results back in-session |
| terminal background + persist_on_release | yes | NO — dies with the host process | long jobs inside one long-lived host |
| cronjob | yes (persistent store) | fires only while a Hermes process ticks the scheduler | scheduled/recurring work |
| detached `hermes chat --oneshot` (setsid) | yes | yes — reparented out of the host's process group | hours-long fire-and-forget batch work |

## Pitfalls

- A backgrounded delegate child is process-local — never promise it will
  finish after the user leaves; move the work to a detached process.
- Unattended workers never run git (no commit/push): N workers committing
  one repo collide; verify artifacts and commit centrally instead.
- Fresh-context workers hallucinate defaults and citations unless the
  prompt forbids it: require content derived from the target's real
  files, and "never invent" spelled out explicitly.
- Divide-and-report makes completion checkable: N groups × M items is a
  count the parent can verify against disk before claiming done.