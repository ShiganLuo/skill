# Exotic Wi-Fi chip families (out-of-tree driver territory)

These vendors are absent from mainline and from distro pci.ids databases.
Identification and drivers live in community/vendor GitHub repos only.

| Vendor:device | Chip | Driver situation |
|---|---|---|
| `a69c:*` / `368b:*` | AICsemi AIC8800 family (Wi-Fi 6, BT 5.x) | Not mainline. USB community driver: shenmintao/aic8800d80 (best maintained, kernel 7.x ok). PCIe variant (e.g. `a69c:8d80` PCIe card): neoabneo/AIC8800D80-PCIe-Linux-Driver — panics on this host, banned. |

## AIC USB dual-stage enumeration (M80 / PX9H lesson, 2026-10-14)

AIC USB dongles have TWO USB IDs: boot-ROM stage (e.g. `a69c:8d84`) and
operational stage (e.g. `a69c:8d83`, `368b:8d84/8d81`). The `aic_load_fw`
module owns the boot stage (syscfg writes + firmware upload + start_app, then
the device re-enumerates); `aic8800_fdrv` owns ONLY the operational stage.

- NEVER add a boot-stage PID to fdrv's ID table: it binds, firmware upload
  "completes", then LMAC handshake times out -110 (boot stage has no message
  endpoints). Upstream maintainer explicitly rejects such mappings.
- M80 (chip_mcu_id=1) needs a SHORT Windows-style boot: 0x40100020|bit0,
  0x40500010=2, 0x40506024 mask ff=df, then upload ONLY
  `fmacfw_8800m80_u02.bin` (324720B, sha256 8ee13446...) to 0x120000 +
  start_app. Skip all BT patch layers. The stock D80
  `fmacfw_8800d80_u02.bin` (358072B) EXCEEDS M80 RAM and always dies writing
  0x170400 (issue #58 same root cause).
- After one successful boot the firmware PERSISTS in chip flash: the device
  enumerates directly in operational stage on every subsequent power-up.
- Proven working setup lives at `~/src/aic8800d80/` on this host (patched
  tree + install/load/unload scripts); full write-up:
  `~/mercury-px9h-wifi-setup.md`.

## Host-specific warning: this server

- The PCIe card in this machine was AIC8800D80 PCIe (`a69c:8d80` PCIe, slot
  17:00.0) — REMOVED after dual hard-panics (driver probe + VFIO). Do NOT
  load `aic8800D80_fdrv` (note D80 suffix) on this host; the
  `/etc/modprobe.d/blacklist-aic8800D80.conf` fuse stays in place.
- The USB dongle (Mercury PX9H, boot `a69c:8d84` → work `a69c:8d83`) is the
  approved Wi-Fi path: different module names (`aic8800_fdrv`), different
  bus, zero PCIe interaction, no panic risk.
- Residual-kernel-module gotcha: after replacing .ko files on disk, modules
  already loaded keep running OLD code; `insmod` then fails `File exists`.
  Unload in dependency order (fdrv before load_fw) before insmod.
- A broken leftover DKMS tree (`/var/lib/dkms/*` missing dkms.conf) makes
  `dkms status` itself error out and breaks any `dkms status | grep` logic;
  test with `[ -d /var/lib/dkms/<name> ]` instead.
