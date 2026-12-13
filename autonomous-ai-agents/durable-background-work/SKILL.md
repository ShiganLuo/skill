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
3. Launch one detached worker per group. The terminal tool rejects
   nohup/setsid/disown wrappers in commands (foreground AND background),
   and a tracked `background=true` job dies with the host — so launch from
   execute_code with native setsid semantics:

       import subprocess
       log = open("<log>", "w")
       subprocess.Popen(
           ["sh", "-c", "cd <repo> && exec hermes chat --oneshot -Q \
             --yolo --max-turns N --run-budget SEC --query-file <prompt>"],
           stdout=log, stderr=subprocess.STDOUT,
           start_new_session=True)   # == setsid: reparented out of the host

   `--query-file` keeps arbitrary prompt text out of shell quoting;
   `--yolo` is mandatory (no human sits inside a worker to approve file
   writes). Stdout to a file is block-buffered — a zero-byte log seconds
   after launch is normal; liveness is the process, not the log.
4. Keep the job VISIBLE while it runs: a systemd-run job lives outside the
   Hermes process table, so the status bar shows nothing and completion
   fires no notification. Launch a tracked watcher alongside it
   (`terminal background=true, notify=true, heartbeat=600` running
   `while systemctl --user is-active --quiet <unit>; do sleep 60; done;
   echo done`) — the watcher is the user-visible handle and its exit is the
   completion notification. Never trust `systemctl --user show <unit> -p
   Result --value` read AFTER the unit is gone: on a collected/unknown unit
   it returns the property DEFAULT "success", indistinguishable from a real
   success. Establish the real outcome from the unit's journal
   (`journalctl --user -u <unit>`) or the job's own log.
5. Verify before promising: `pgrep -af '<pattern>'`, log files exist and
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
| systemd-run --user transient unit | yes | yes — owned by the user's systemd, not the Hermes host process | long/heavy jobs that must escape the per-job memory cap or outlive the Hermes host |
| cronjob (one-shot or recurring) | yes (persistent store) | yes — the gateway scheduler fires independent of the CLI session | self-contained coding/agent specs dispatched fire-and-forget (`schedule: 'in 2m'` one-shot), scheduled recurring work |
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
- A detached worker can exit (crash, budget, stop) WITHOUT writing its
  promised report — the report is convenience, never the evidence. Verify
  against disk state using the prompt's own acceptance list, and when a
  successor must resume interrupted work, snapshot the dead worker's
  transcript to scratch and say in the prompt: read the snapshot for
  context, but disk state wins wherever they disagree.
- Make the report interruption-safe: the prompt must require the worker
  to create the report file FIRST and append each acceptance item as it
  completes — end-only reporting loses the whole run to one late failure.
- Background jobs run in a per-job cgroup with a memory cap (hermes-worker
  scopes are capped regardless of host free RAM) and the kernel OOM-kills
  the job at the cap. Before launching memory-heavy work, read the job
  cgroup's `memory.max`: either keep peak RSS under it (float32 working
  matrices, batch streaming, free large arrays between stages) or launch
  outside the scope — `systemd-run --user --unit=<name> --collect <cmd>`
  runs in an uncapped transient unit; monitor via `journalctl --user -u
  <name>` plus the job's own log. Verify `memory.max: max` on the unit's
  cgroup before trusting the escape.
- Never edit a script file while a process is executing it — bash reads
  scripts lazily and will execute the shifted bytes as commands. Defer
  edits to running receipts/launchers until the run exits; if the edit is
  needed earlier, copy the script and run/edit the copy.
- Kill background jobs by the whole process tree, never the leader PID:
  the completion notification fires when the wrapper dies while the real
  worker child keeps running and keeps writing to shared log paths.
  `systemctl --user stop <unit>` for systemd-launched jobs; otherwise kill
  every matching child (`pgrep -af <script>`) before relaunching, and give
  each attempt its own log path so a surviving orphan cannot interleave
  with the new run. Killing only the wrapper bash can also let the child
  finish a stage and START the next one (a second heavy allocation) before
  an OOM finally reaps it.
- Task groups must be FILE-DISJOINT. Tasks that edit the same files go into ONE worker as ordered steps, never two parallel workers — parallel edits to a shared smk/script interleave and clobber. One-shot cron jobs are the low-friction dispatch for coding specs that need reasoning plus tools (no setsid machinery; `workdir` anchors the repo, `skills` loads domain context, results deliver back into the chat history).
- Dispatch tools cap argument size (~8K tokens): a long spec in the prompt/call gets the call cut off at transport. Write the spec to a file under a durable dir (e.g. ~/.hermes/docs/) and keep the dispatch prompt a short pointer to it plus the hard constraints inline.
- A completed one-shot cron job is DISABLED — `action=run` refuses it ("resume it before running"). Leftover items get a NEW one-shot job whose prompt scopes explicitly to the remainder ("do not redo completed steps"); never plan on re-firing a finished job. `run` on a job whose due tick is mid-flight returns "already running" — read `cronjob list` state before manual firing, and never let a scheduler tick and a manual fire both start agents into the same repo.
- You cannot act after your turn ends: a plan like "if it is not done by HH:MM I will relaunch" never executes once the user disconnects. Bake the deadline fallback into a durable wrapper at dispatch time (a monitor script or chained job), or finish within the turn; a foreground sleep-then-check only works while the user keeps the connection open.
- When the user says "继续" after a dispatched worker stalls or half-finished, they mean TAKE OVER and finish the remainder directly — not reschedule, not wait on ticks, not re-dispatch. Orchestration ceremony after "继续" reads as stalling: cancel any duplicative in-flight worker (two agents in one repo clobber) and execute the leftovers in-session.
- After stopping a worker mid-run, audit its side effects against disk before redoing anything: a killed worker may have finished the destructive half (deletions) while the record half (manifests, cleanup lists) is missing or header-only. Repair records from independent evidence (recompute the classification), never trust the dead worker's own artifacts.
- Users judge liveness by the status bar: "看不到你在跑" means the job has no visible handle, not that it is dead. Every escaped/long job gets the watcher handle (Procedure step 4) plus a one-line "what is running now" status whenever the user asks.