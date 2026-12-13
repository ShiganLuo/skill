# Troubleshooting

### Voice not working
1. Check `stt.enabled: true` in config.yaml
2. Verify provider: `python -c "import pm; pm.sync_venv(['stt-whisper'], explicit=True)"` or set API key
3. In gateway: `/restart`. In CLI: exit and relaunch.

### Tool not available
1. `hermes tools` — check if toolset is enabled for your platform
2. Some tools need env vars (check `.env`)
3. `/reset` after enabling tools

### Model/provider issues
1. `hermes doctor` — check config and dependencies
2. `hermes auth` — re-authenticate OAuth providers (or `hermes auth add <provider>`)
3. Check `.env` has the right API key
4. **Copilot 403**: `gh auth login` tokens do NOT work for Copilot API. You must use the Copilot-specific OAuth device code flow via `hermes model` → GitHub Copilot.

### Changes not taking effect
- **Tools/skills:** `/reset` starts a new session with updated toolset
- **Config changes:** In gateway: `/restart`. In CLI: exit and relaunch.
- **Code changes:** Restart the CLI or gateway process

### web_extract shows a stale page (result caching)
`web_search`/`web_extract` cache results for 20 minutes (PR #94618) — a
repeat fetch of the same URL within the TTL is served from cache, which
can look like "my website changes aren't showing up."

Automatic carveouts (always fetched live, never cached):
- localhost / 127.0.0.1 / `*.local` / `*.localhost` / single-label LAN
  hostnames / private + link-local IP ranges (dev servers, hot-reload
  builds, chat-GUI artifact previews)
- URLs matched by `security.website_blocklist`
- failed responses and keyless-rescue-served responses

Developing a site tested over the PUBLIC internet (Vercel/Netlify
preview, ngrok/cloudflared tunnel, staging domain)? Public DNS isn't
auto-carved-out — list the host in config.yaml:

```yaml
web:
  cache_exempt_hosts:      # always fetched live; effective immediately
    - mysite.vercel.app
    - "*.ngrok-free.app"
    - mysite.dev           # suffix match: also covers preview.mysite.dev
```

Blunt instruments: `web.cache_ttl_minutes: 1` (min) or
`web.cache_enabled: false` disables both caches entirely.

### Skills not showing
1. `hermes skills list` — verify installed
2. `hermes skills config` — check platform enablement
3. Load explicitly: `hermes -s name` (or the skill's own `/<name>` slash command)

### Gateway issues
Check logs first:
```bash
grep -i "failed to send\|error" ~/.hermes/logs/gateway.log | tail -20
```

Common gateway problems:
- **Gateway dies on SSH logout**: Enable linger: `sudo loginctl enable-linger $USER`
- **Gateway dies on WSL2 close**: WSL2 requires `systemd=true` in `/etc/wsl.conf` for systemd services to work. Without it, gateway falls back to `nohup` (dies when session closes).
- **Gateway crash loop**: Reset the failed state: `systemctl --user reset-failed hermes-gateway`

### Platform-specific issues
- **Discord bot silent**: Must enable **Message Content Intent** in Bot → Privileged Gateway Intents.
- **Slack bot only works in DMs**: Must subscribe to `message.channels` event. Without it, the bot ignores public channels.
- **Windows-specific issues** (`Alt+Enter` newline, WinError 10106, UTF-8 BOM config, line endings): see `references/windows-quirks.md`.

### Auxiliary models not working
If `auxiliary` tasks (vision, compression, session_search) fail silently, the `auto` provider can't find a backend. Either set `OPENROUTER_API_KEY` or `GOOGLE_API_KEY`, or explicitly configure each auxiliary task's provider:
```bash
hermes config set auxiliary.vision.provider <your_provider>
hermes config set auxiliary.vision.model <model_name>
```

### "Reset permissions" / auto-approving everything
See `references/security-privacy.md` — wipe the "Always allow" stores, don't touch yolo mode.

### Composer paste: the chat input "won't paste" (but the terminal pastes fine)
The composer post-processes every paste. At/over 5 lines or 2000 chars it
collapses: the full text is written to `$HERMES_HOME/pastes/paste_N_HHMMSS.txt`
and the composer gets a `[Pasted text #N: X lines → path]` placeholder
instead of the text. The placeholder is expanded back into the prompt at
submit, so nothing is lost — but it reads as a failed paste, and since the
shell inserts the same content inline, it looks like a Hermes bug.

Diagnosis, in order:
1. If the paste works at the shell prompt in the same terminal, the
   terminal/clipboard layer is fine (that shortcut is consumed by the local
   terminal emulator and never reaches the app; over SSH it stops at the
   client). Skip clipboard debugging and look at the composer layer.
2. `ls -lt $HERMES_HOME/pastes/` — a file matching the attempt time proves
   the paste arrived and was collapsed; its content is the paste verbatim.
3. No file and nothing inserts → reproduce against a live TUI (below).
   Content that appears only after the NEXT keystroke = the bracketed-paste
   end mark (`ESC[201~`) was dropped in transit (SSH glitch, tmux); the CLI
   buffers input and flushes it as one paste later — late, not lost.

Knobs — top-level keys in `config.yaml`, read at CLI startup (new session
required); `0` disables each check:
```yaml
paste_collapse_threshold: 5           # line threshold
paste_collapse_char_threshold: 2000   # character threshold
paste_collapse_threshold_fallback: 5  # same, for terminals without bracketed paste
```
Raise (e.g. 30 / 8000) rather than disabling: a multi-hundred-KB paste
inline stalls the composer render.

Live repro for composer input questions:
1. `terminal(command="hermes", pty=true, background=true)` — a fresh TUI in
   its own pty session.
2. `process_manage(action="write")` raw bracketed-paste bytes
   (`\u001b[200~<text>\u001b[201~`); type plain characters for comparison.
3. `process_manage(action="poll")`: an app-issued marker such as
   `[Pasted text #` in the rolled output proves the paste handler ran (tty
   echo cannot produce it); short text on the `❯` composer line proves
   insertion.
4. Never submit; `process_manage(action="kill")`, then delete test files you
   created in `$HERMES_HOME/pastes/` so they don't pollute the user's paste
   history.

### Session occupancy, liveness, and resume
- `hermes --resume <id>` on a session another live process holds is refused — per-session exclusivity (at most one live owner per stored session) is enforced unconditionally, no take-over switch exists: "This chat is open in another Hermes window/terminal. Use it there, or start a new chat here." The holder must exit first.
- To find who owns a session and whether it is still alive, read `~/.hermes/runtime/active_sessions.json`: entries carry session_id, pid, surface (cli/gateway/…), started_at. Live owner = entry whose pid is alive (dead entries are pruned at the next acquire). Do not infer ownership from `ps` or terminal (pts) inspection — a gateway-held session shows the gateway's pid, and several long-running TUIs may have nothing to do with the session asked about.
- To watch a session's progress without entering it, use the `session_search` scroll shape (session_id + around_message_id): the tail's message timestamps show whether it is still writing (a fresh message within the last minute = alive and mid-task); `messages_after: 0` means the transcript end has been reached.

