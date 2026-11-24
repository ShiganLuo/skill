---
name: gated-network-egress
description: Use when outbound traffic stalls behind a network gateway.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [network, tls, ssh, proxy, campus, egress, troubleshooting]
    related_skills: [blocked-page-recovery, workflow-container-runtime]
---

# Gated-Network Egress

## When to Use

- A fetch/download works from curl but fails from Python (or vice versa)
  on a host behind an admission gateway.
- git push / SSH commands hang with no output while HTTPS traffic works.
- HTTP(S) requests land on a login page or present a bogus certificate.
- Provisioning a new server on a filtered network (campus/corporate).

On networks behind an admission gateway (campus Dr.COM-style), outbound
traffic fails in three distinct modes that look similar from the command
line but need different fixes. Triage by WHAT works, not by the error text.

## Triage: which mode is this?

| Observation | Mode | Fix |
|---|---|---|
| curl works, Python (requests/urllib) fails on the same URL | TLS ClientHello dropped (post-quantum key share) | Restrict TLS Groups — see below |
| curl AND Python both get redirects to a login page / fake cert | Portal not authenticated | Keep-alive login script (repo doc) |
| `git push` / `ssh -T git@github.com` hangs with no output | Outbound port 22 blackholed | Route SSH over 443 — see below |

Always probe with `timeout 15 <cmd>`: blackholed ports HANG instead of
refusing, and an untimed probe looks like a working-but-slow command.

## Mode 1: Python TLS fails while curl works

Newer OpenSSL (3.5+, bundled with Python 3.14+ and current miniconda
images) offers the X25519MLKEM768 post-quantum key share by default;
gateways that mishandle the larger ClientHello drop it silently. curl on
the same host usually links an older OpenSSL and works — that asymmetry
is the tell. Verify with `python -c "import ssl; print(ssl.OPENSSL_VERSION)"`
vs `curl -V`. Do NOT chase proxies or DNS first.

Fix: restrict key-exchange groups to classical schemes and export it for
every Python network tool (and for conda/pip inside container `%post`):

```bash
OPENSSL_CONF=/path/to/templates/openssl_classic.cnf python <network tool>
```

The config (`templates/openssl_classic.cnf`) sets
`Groups = X25519:P-256:P-384` under `[system_default_sect]`. Harmless on
healthy networks. The container-build variant of this rule lives in
workflow-container-runtime (ship the cnf via `%files`, export before the
conda commands in `%post`).

## Mode 2: portal interception

All HTTP/HTTPS redirected to a login page, HTTPS certs fake (a "Web secure
CA" instead of the real CA), DNS forged. The client IP is not admitted.
Fix is authentication, not tooling: the keep-alive + auto-login script and
protocol notes live in `Omics/docs/server_no_internet_troubleshooting.md`
(campus_auth.sh in its appendix; cron it every 10 min).

## Mode 3: SSH port 22 blackholed

GitHub serves SSH on 443 as an official fallback. Add to `~/.ssh/config`
(see `templates/ssh_github_443_config`):

```
Host github.com
    HostName ssh.github.com
    Port 443
```

An existing `Host github.com` block needs no edit: ssh_config takes the
FIRST value per option across matching blocks, so a later block supplying
HostName/Port merges with an earlier block's IdentityFile. Verify with
`timeout 15 ssh -T git@github.com` before pushing.

## Pitfalls

- A blackholed port produces a silent HANG, not `Connection refused` —
  always wrap connectivity probes in `timeout`, or the diagnosis stalls
  with the connection.
- "curl works, Python fails" is a CLIENT TLS problem, not a blocking
  problem: compare the two stacks' OpenSSL versions before any proxy/DNS
  detour or archive-fetch workaround.
- The OpenSSL Groups workaround is safe to leave exported permanently on
  affected hosts; it only removes the post-quantum offer.
