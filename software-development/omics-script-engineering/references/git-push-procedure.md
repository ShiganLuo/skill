# Git push procedure for this repo (github.com over SSH)

The repo remote is SSH; direct `git push` hangs until the SOCKS proxy is
configured. Sequence: check `git config core.sshCommand`; if unset, set
`git config core.sshCommand "ssh -o ProxyCommand='nc -X 5 -x 127.0.0.1:1080 %h %p'"`
(SOCKS proxy on 127.0.0.1:1080 — GFW blocks github SSH; campus portal must
be authenticated first, see memory). Verify reachability once with
`timeout 15 ssh -o ProxyCommand=... -T git@github.com` before pushing.

If push is rejected (fetch first): `git fetch` and inspect BOTH directions
(`main..origin/main` and `origin/main..main`) — this repo is shared across
sessions and remote is often dozens of commits ahead. Rebase, resolve
conflicts conservatively (in `run.sh` example-command blocks, prefer the
remote's commented-out form and fold local edits into it as comments),
`git add <file> && git -c core.editor=true rebase --continue`, then push.
Do not merge or force-push unless the user asks.

Commit style: follow existing history — `feat(scope):`/`fix(scope):` prefix,
English or Chinese body both appear; match the most recent commits.
