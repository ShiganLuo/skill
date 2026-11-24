---
name: docker-subnet-conflicts
description: Use when Docker subnet collides with real LAN ranges.
tags: [docker, networking, linux, routing, daemon.json, captive-portal]
author: curator
version: 1
license: MIT
---

# Docker Subnet Conflicts with Real Networks

## When to use
- The HOST (not the containers) cannot reach hosts that are definitely on its
  connected LAN — captive portal login page won't open, gateway or intranet
  service unreachable — with `No route to host` or instant timeouts, while DNS
  resolves fine.
- Strong tell: the failing connection's **source address is docker0's IP**
  (e.g. 172.17.0.1), or `ip neigh` shows the target `FAILED` on docker0.

## Root cause
Docker's default `bip` is 172.17.0.1/16, and its default address pool for
user-defined networks spans 172.17.x–172.31.x. When the real network uses those
ranges, the kernel's connected route via docker0 beats the default gateway for
on-LAN destinations, and ARP dies in the bridge (fails instantly with `linkdown`
when no containers are attached). Captive portals are an early victim: the
portal redirect target is a private IP on the LAN.

## Diagnosis

```bash
getent hosts <target>    # resolves to a 172.16/12 private IP?
ip route get <ip>        # dev docker0 → hijack confirmed
ip neigh | grep <ip>     # FAILED on docker0
ip -br addr              # which interface really holds that subnet
ip route                 # 172.x connected route via docker0 = the smoking gun
```

## Fix — move Docker out of 172.16/12

Edit `/etc/docker/daemon.json` (MERGE with existing keys such as
`registry-mirrors`; never overwrite the file blindly):

```json
{
  "bip": "10.200.0.1/16",
  "default-address-pools": [
    {"base": "10.201.0.0/16", "size": 24}
  ]
}
```

```bash
docker ps -a             # check side effects first (see pitfall below)
sudo systemctl restart docker
```

## Verification
- `ip -br addr show docker0` shows the new bip (e.g. 10.200.0.1/16)
- `ip route | grep 172.17` returns nothing
- `docker info` shows Server Version (daemon back up)
- The real reachability test needs the affected network (e.g. reconnect to the
  captive-portal WiFi); from another network the target is legitimately
  unreachable — say so instead of faking a green result.

## Pitfalls
- Set BOTH `bip` (docker0) and `default-address-pools` (user-defined networks):
  the default pool reaches 172.31.x, which may be the LAN's client range —
  fixing only docker0 leaves container networks able to collide later.
- `systemctl restart docker` disrupts running containers. Check `docker ps -a`
  first; if containers are up, warn the user before restarting.
- Explicit `subnet:` entries in compose files bypass `default-address-pools`.
  If the conflict persists, scan compose files for hardcoded 172.16/12 subnets.
- If daemon.json is lost (Docker reinstall/upgrade), the defaults return
  silently — re-check `ip route` for 172.x connected routes via docker0.
- Pick replacement ranges after a quick `ip route` look at networks the machine
  actually joins: 192.168.x collides with home routers, 10.x with enterprise
  LANs. 10.200/10.201 worked for one office LAN but is not universally safe.
- Symptom direction distinguishes this from container-outbound problems
  (containers can't reach internet): here the HOST is broken toward LAN hosts.

## Reference Files
- `references/docker-subnet-lan-conflict.md` — worked case: Panabit captive
  portal on IIMVLAN (172.17.41.250 server, 172.31.x clients), full evidence
  chain and applied fix.
