---
name: hermes-gateway-diagnostics
description: "Use when a messaging platform gets no reply despite config."
version: 1.0.1
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [hermes, gateway, messaging, feishu, lark, telegram, troubleshooting]
---

# Hermes Gateway Messaging Platform Diagnostics

## When to Use

- A configured messaging platform (Feishu/Lark, Telegram, Discord, Slack,
  ...) gets no response to messages.
- The gateway logs `WARNING gateway.run: No messaging platforms enabled`.
- Platform credentials/settings were just added or changed and may not be
  live yet.

General gateway ops — linger, WSL2, crash loops, log locations — live in the
`hermes-agent` skill; this skill is the platform-connectivity flow.

## Core fact

The gateway is a systemd user service (`hermes-gateway`) that reads `.env`
and `config.yaml` ONCE at startup. The most common failure shape: platform
credentials or settings were added/changed AFTER the gateway started, so the
running process never saw them — the files on disk look correct while the
process is blind to them. Always diagnose against the RUNNING process, never
the files alone.

## Procedure

1. Service state + start time:
   ```
   systemctl --user status hermes-gateway
   ```
2. Journal for platform state. Prefer the journal over
   `~/.hermes/logs/gateway.log` — the log file can miss adapter lines that
   only reach the journal:
   ```
   journalctl --user -u hermes-gateway --since "<service start>" --no-pager
   ```
   - `No messaging platforms enabled` → the process saw no platform
     credentials at all (stale process or empty .env).
   - A warning that platforms default to pairing/allowlist and will deny
     unknown senders → connections may be fine; the sender is not
     allowlisted (step 7).
3. Timestamp check — config newer than the process means the process never
   loaded it:
   ```
   stat -c '%y %n' ~/.hermes/.env ~/.hermes/config.yaml
   ```
4. Confirm what the process ACTUALLY has (files can lie; /proc cannot):
   ```
   cat /proc/$(systemctl --user show hermes-gateway -p MainPID --value)/environ \
     | tr '\0' '\n' | grep -c FEISHU        # 0 = platform vars absent
   ```
   Substitute the platform's env prefix (TELEGRAM, DISCORD, SLACK, ...).
5. Fix: `systemctl --user restart hermes-gateway`. Safe even when no platform
   is currently active — worst case it logs the no-platforms warning again.
6. Verify the adapter CONNECTED, not just that the gateway started — absence
   of errors is not evidence. Grep the platform's own tag in the journal;
   each adapter logs a distinctive connect line, e.g. Feishu/Lark:
   ```
   [Lark] connected to wss://msg-frontier.feishu.cn/ws/v2 ... [conn_id=...]
   ```
7. Connected but messages still ignored → allowlist policy. Platforms deny
   unknown senders by default; the user's id must be in
   `<PLATFORM>_ALLOWED_USERS` (e.g. `FEISHU_ALLOWED_USERS`), or the platform
   explicitly opened via `GATEWAY_ALLOW_ALL_USERS=true` plus open
   dm_policy/group_policy.

## Pitfalls

- NEVER conclude "the platform is configured" from reading `.env` — verify
  inside the running process (step 4). A gateway started days before the
  config edit runs happily with zero platforms despite perfect files.
- Restart the gateway as part of ANY platform credential/config change, not
  as a later debugging step — the new config has no effect until restart.
