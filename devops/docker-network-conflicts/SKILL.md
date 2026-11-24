---
name: docker-network-conflicts
description: "Use when intranet hosts unreachable — Docker subnet hijack."
version: 1.0.0
author: Hermes Agent
license: MIT
tags: [docker, networking, routing, captive-portal, daemon-json]
related_skills: [docker-networking-on-cloud, docker-ssh-tunnel-networking, linux-system-administration]
metadata:
  hermes:
    tags: [docker, networking, routing, captive-portal, daemon-json]
    related_skills: [docker-networking-on-cloud, docker-ssh-tunnel-networking, linux-system-administration]
---

# Docker Network Conflicts (subnet route hijack)

## When to Use

- Intranet / VPN / captive-portal host unreachable ("No route to host", portal page won't open) on a machine that runs Docker
- `ip route get <intranet-ip>` resolves to dev docker0 or br-*
- Works on other networks but not the office/campus/lab network

Docker's default address space occupies 172.16/12: docker0 = 172.17.0.1/16, and
auto-allocated user-defined networks span roughly 172.18–172.31.x. Any real network
using 172.16/12 (corp/campus VLANs, captive portals, lab intranets) gets its routes
hijacked by Docker's CONNECTED routes — connected routes beat the default gateway,
so packets to intranet hosts die inside the bridge.

## Symptoms

- Captive-portal login page won't open (e.g. Panabit `oauth2.panabit.com:8080`)
- `curl`/`ping` to an intranet IP fails with "No route to host", source IP is 172.17.0.1
- `ip neigh` shows the target as `FAILED` on docker0
- Works fine on other networks (phone hotspot) — the conflict is network-specific

## Diagnosis (in order)

```bash
ip -br addr; ip route            # look for 172.16/12 connected routes via docker0/br-*
ip route get <target-ip>         # resolves to dev docker0/br-* → hijack confirmed
ip neigh | grep <target-ip>      # FAILED on docker0 = packets die in the bridge
curl -sv --noproxy '*' --max-time 5 http://<target>:<port>   # source 172.17.0.1 confirms
```

## Fix (durable): move Docker out of 172.16/12

Merge into /etc/docker/daemon.json (keep existing keys like registry-mirrors):

```json
{
  "bip": "10.200.0.1/16",
  "default-address-pools": [
    {"base": "10.201.0.0/16", "size": 24}
  ]
}
```

Then `sudo systemctl restart docker`. Both keys are needed: `bip` moves docker0,
`default-address-pools` moves future user-defined networks.

## Pitfalls

1. **Restart drops running containers.** Check `docker ps -a` and `docker network ls`
   first; announce if workloads are up. Empty state = safe to restart.
2. **Pools only affect NEW auto-allocated networks.** Compose files with explicit
   `subnet:` keep whatever they declare — scan local compose projects for explicit
   172.x subnets after the fix.
3. **Both ends collide.** Docker's default span (172.17–172.31) can hit BOTH a
   server range (172.17.x) and a client range (172.31.x) of the same real network.
   Fix docker0 (bip) AND pools in one go.
4. **Verification is instant, testing is not.** The bad route disappears immediately
   (`ip route | grep -c '172\.17'` → 0), but a captive portal can only be actually
   tested after re-associating to that network (e.g. reconnect WiFi) — that step
   cuts internet access, so let the user do it and report the self-check commands.
5. **Band-aid (not primary):** `sudo ip route add <target>/32 via <gw> dev <iface>`
   works per-target per-network and recurs for every new target. Prefer the
   daemon.json fix.

## Verification

```bash
ip -br addr show docker0                 # new pool IP (e.g. 10.200.0.1/16)
ip route | grep -c '172\.17'             # → 0
ip route get <target-ip>                 # via the real gateway, NOT docker0
docker ps                                # pre-existing containers back up
```

Real-world anchor (2026-11): IIMVLAN Panabit captive portal
(oauth2.panabit.com → 172.17.41.250:8080, client 172.31.229.8) would not open;
hijack confirmed via `ip neigh` FAILED on docker0; fixed with the daemon.json
above. Full case transcript: references/case-iimvlan-panabit.md.
