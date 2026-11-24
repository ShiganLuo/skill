# Kernel panic forensics: reconstructing a crash that left no logs

A true panic freezes all CPUs instantly: nothing reaches disk and the journal
just stops. Reconstruct from file state, not from logs.

## First triage

- `journalctl --list-boots` — locate the previous boot; `journalctl -b -1 -n 30`
  shows its last flush, which can lag the actual death by minutes.
- Current boot is sane and the module is absent from `lsmod` → the crash
  artifact did not persist. Clean up deliberately; do not assume it will recur
  on reboot (check for auto-load fuses before concluding anything).

## File-timeline reconstruction (the primary tool)

`find <path> -printf '%T+ %8s %p\n' | sort`

- The mtime sequence shows how far the run got before death.
- Recently written files that are **0 bytes** were dirty page cache at death:
  ext4 commits every ~5 s, so the last seconds of a crashed run never reach
  disk. A build that succeeded earlier in the same run can still show 0-byte
  outputs — file SIZE, not mtime, is the evidence of what persisted.
- Death window = mtime of the last step that left complete files → the first
  step that left nothing/empty.

## Classify the death

| Evidence | Meaning |
|---|---|
| Journal/kern.log just stop mid-stream, nothing after | panic or hard hang |
| Full "Out of memory: Killed process" dump in kern.log | OOM kill, not a panic — check kernel logs before blaming a driver |
| `watchdog: BUG: soft lockup` / hung-task traces present | stall with partial logging, system limped |
| Machine rebooted although `cat /proc/sys/kernel/panic` is 0 | a hardware watchdog reset it — on BMC servers check the BMC SEL (`ipmitool sel list`) for OS-watchdog action |

## Evidence sources, in order

- `journalctl -b -1 -k`, `/var/log/kern.log`, `/var/log/syslog` (root may be
  required for kernel ring buffer access)
- `/sys/fs/pstore/` and `/var/crash/` — empty unless kdump/pstore was already
  configured; their emptiness is not evidence of anything
- BMC SEL via `ipmitool sel list` — hardware-level events including watchdog
  resets and CPU errors that never reach the OS
- If nothing was captured: set up kdump BEFORE the next attempt, or the next
  panic will be equally unrecoverable.
