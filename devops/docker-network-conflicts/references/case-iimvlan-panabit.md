# Case: IIMVLAN Panabit captive portal unreachable (2026-11-13)

## Report
User: "IIMVLAN登陆验证页面无法打开" with the portal URL
`http://oauth2.panabit.com:8080/?wlanuserip=172.31.229.8&...&paip=172.17.41.250&vlan=4001.0&...`
(client MAC e8:65:38:9a:00:39 = the machine's wlp4s0).

## Evidence chain
1. DNS: `getent hosts oauth2.panabit.com` → 172.17.41.250 (private, Panabit gateway).
2. `curl` to 172.17.41.250:8080 → `connect ... from 172.17.0.1 ... No route to host`
   (source 172.17.0.1 = docker0 — the smoking gun).
3. `ip -br addr`: wlp4s0 = 10.62.168.88/24 (phone hotspot at the time), docker0 =
   172.17.0.1/16, route table had `172.17.0.0/16 dev docker0 proto kernel scope link`.
4. `ip neigh`: `172.17.41.250 dev docker0 FAILED` — ARP died in the bridge.
5. `docker ps -a` and `docker network ls`: empty (no user networks) → safe to restart.

## Fix applied
/etc/docker/daemon.json (merged, kept registry-mirrors):
```json
{
  "registry-mirrors": ["https://docker.1panel.live"],
  "bip": "10.200.0.1/16",
  "default-address-pools": [{"base": "10.201.0.0/16", "size": 24}]
}
```
`sudo systemctl restart docker` → docker0 became 10.200.0.1/16,
`ip route | grep -c '172\.17'` → 0, docker 29.8.1 healthy.

## Outcome
Route hijack gone. User instructed to rejoin IIMVLAN and open the portal; also
noted the machine had been surviving on the phone hotspot precisely because the
captive portal never loaded. Self-check commands handed to the user:
`ip route get 172.17.41.250` (must show via wlp4s0 gw) and a bare `curl` to the
portal URL.

## Why this recurs
Ubuntu + Docker default install: docker0 always claims 172.17.0.0/16. Campus/corp
nets that put servers in 172.17.x (or clients in 172.31.x, inside Docker's default
allocation span) will collide again after any Docker reinstall/daemon.json reset.
