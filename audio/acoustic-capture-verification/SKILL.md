---
name: acoustic-capture-verification
description: "Use when verifying a mic picks up real sound, not crosstalk."
tags: [audio, microphone, verification, alsa, hda, testing, signal-processing]
metadata:
  hermes:
    tags: [audio, microphone, verification, alsa, hda, testing]
    related_skills: [linux-hardware-troubleshooting]
---

# Acoustic Capture Verification

## When to Use

- Deciding whether a mic/capture path is genuinely alive (fix verification, overnight auto-test loops, regression checks)
- A capture looks "dead" and you must distinguish rig bug from real dead hardware
- Any acoustic test where the speaker and mic share a device (loopback-style checks)

Support files: `scripts/mic_liveness.py` (silent verdict: ALIVE/DEAD/CAP_FAIL from a capture file,
exit code 0/1/2); `references/msi-al274-mic-case.md` (worked case: MSI ALC274 matrix results + traps);
`references/audio-test-pitfalls.md` (rig bugs that fake dead mics, companion-processor escape hatch,
module-signing gate — read BEFORE launching any multi-combo pin matrix).

## Long silent test-loop discipline (user-validated)

When running an autonomous overnight loop ("keep silent-testing until X works"): the loop must
define its exhaustion point UP FRONT and escalate instead of grinding new variant matrices
forever. When every combination of the planned space is DEAD, STOP and deliver a status report
that names the single physical step the user must do (EC reset, BIOS reset, reboot, …) with a
comparison of options. The user's morning complaint "还没找到解决办法吗" was about the missing
escalation, not about the testing. Verified-good format for that handoff: one-line verdict →
evidence chain (numbered, each item testable) → table of remaining paths with what the user
must physically do → recommended order. Also: rig bugs (all-zero capture from mixer reset) must
be excluded before any DEAD verdict is trusted — re-validate the rig against a known-dead AND a
known-alive (synthetic injection) sample each time the capture path is rebuilt.

Rigorously verify that a capture device (mic) picks up **real acoustic signal** — wher...[truncated]