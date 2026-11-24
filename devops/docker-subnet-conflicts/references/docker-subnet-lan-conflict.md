# Docker subnet route conflict — worked case (captive portal login page)

## Symptom
Captive-portal login page (`http://oauth2.panabit.com:8080/?wlanuserip=172.31.229.8...`)
would not open on office WiFi (IIMVLAN). DNS looked fine but the page never loaded;
the user had fallen back to a phone hotspot.

## Evidence chain
1. DNS fine: `getent hosts oauth2.panabit.com` → 172.17.41.250 (in-network Panabit
   gateway; client IP 172.31.229.8, client MAC matched this machine's wlp4s0).
2. curl failed: `connect to 172.17.41.250 port 8080 from 172.17.0.1 ... No route
   to host` — source 172.17.0.1 is docker0.
3. `ip route` showed `172.17.0.0/16 dev docker0 proto kernel scope link src
   172.17.0.1 linkdown` — the connected route beats the default gateway.
4. `ip neigh` showed `172.17.41.250 dev docker0 FAILED` — ARP dying in the bridge.

Root cause: Docker default subnet 172.17.0.0/16 collides with the LAN's server
range (172.17.x), and Docker's default user-defined-network pool (up to 172.31.x)
collides with the LAN's client range (172.31.x).

## Fix applied
`/etc/docker/daemon.json` (merged with the pre-existing `registry-mirrors` key):

```json
{
  "registry-mirrors": ["https://docker.1panel.live"],
  "bip": "10.200.0.1/16",
  "default-address-pools": [
    {"base": "10.201.0.0/16", "size": 24}
  ]
}
```

Then `sudo systemctl restart docker` (checked `docker ps -a` first — no containers,
no user-defined networks, so restart was side-effect free).

## Verification
- `ip -br addr show docker0` → 10.200.0.1/16
- `ip route | grep -c '172\.17'` → 0
- `docker info` shows Server Version (daemon up)
- End-user step left to the user: reconnect to IIMVLAN and open the portal —
  cannot be verified from another network because the unauthenticated captive
  portal LAN has no internet (switching WiFi would kill an online agent session).

## Reuse notes
- 10.200/10.201 avoids 172.16/12 entirely; 192.168.x is risky (home routers) and
  10.x ranges are common on enterprise LANs — pick replacement ranges after a
  quick `ip route` look at networks the machine actually joins.
- Captive portals are an early victim of this conflict: the portal redirect
  target is a private IP on the LAN, and the login page "just won't open".
- Symptom direction distinguishes this from container-outbound problems: here
  the HOST is broken toward LAN hosts; the containers themselves are fine.
