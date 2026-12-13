# Git push procedure for this repo (github.com over SSH)

Network state CHANGES between sessions — never assume the proxy is needed.
Probe FIRST: `timeout 12 ssh -T git@github.com -o StrictHostKeyChecking=accept-new`.
If it authenticates, push DIRECTLY and make sure `git config core.sshCommand`
is UNSET — a stale ProxyCommand pointing at a dead proxy breaks a working
direct route (observed: proxy :1080 closed while direct SSH worked fine).
Only when direct SSH hangs/fails (GFW blocks github SSH in some network
states) fall back to the SOCKS proxy: set
`git config core.sshCommand "ssh -o ProxyCommand='nc -X 5 -x 127.0.0.1:1080 %h %p'"`
(SOCKS on 127.0.0.1:1080 — the proxy app must be running and the campus
portal authenticated first, see memory), verify reachability once with
`timeout 15 ssh -o ProxyCommand=... -T git@github.com` before pushing, and
unset core.sshCommand after the push so the next session re-probes clean.

If push is rejected (fetch first): `git fetch` and inspect BOTH directions
(`main..origin/main` and `origin/main..main`) — this repo is shared across
sessions and remote is often dozens of commits ahead. Rebase, resolve
conflicts conservatively (in `run.sh` example-command blocks, prefer the
remote's commented-out form and fold local edits into it as comments),
`git add <file> && git -c core.editor=true rebase --continue`, then push.
Do not merge or force-push unless the user asks.

Commit style: follow existing history — `feat(scope):`/`fix(scope):` prefix,
English or Chinese body both appear; match the most recent commits.
