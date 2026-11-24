---
name: linux-hardware-drivers
description: Use when Linux hardware is unrecognized / no driver bound.
version: 1.4.0
author: hermes-curator
license: MIT
metadata:
  hermes:
    tags: [linux, hardware, drivers, dkms, kernel, wifi, pci]
    related_skills: [debugging]
---

# Linux hardware & out-of-tree kernel drivers

## When to use

- `lspci`/`lsusb` shows a device but no network interface (or other node) appears
- `lspci -nnk` shows no "Kernel driver in use" for a device
- A vendor chip needs an out-of-tree kernel module (DKMS) installed or updated
- A module load just crashed/hung the machine and the damage must be triaged

Class: an exotic chip needs a vendor kernel module on an Ubuntu-style server;
covers diagnosis, ID identification, DKMS install, and safe loading.

## Standing rules

- NEVER put `modprobe` of an unverified out-of-tree module inside an install
  script. Keep "install files" and "load module" in separate scripts and load
  only on explicit user go-ahead: a probe that hard-hangs a CPU kills the box
  mid-script, and every unflushed write of that run is lost.
- Before installing, deploy the auto-load fuse:
  `/etc/modprobe.d/blacklist-<module>.conf` containing `blacklist <module>` and
  `install <module> /bin/false` — this is what keeps udev/hotplug/daemons from
  loading the module at next boot without anyone asking.
- Before deliberately loading a risky module, install kdump (`apt install
  kdump-tools` + `crashkernel=256M` kernel parameter): a panic leaves zero logs
  otherwise, so the crash is undiagnosable.
- Check `mokutil --sb-state` before building/loading unsigned modules; Secure
  Boot rejects them at load time.
- Verify before load: `modinfo <module>.ko` must show an alias covering the
  exact device ID and a vermagic matching `uname -r`. Do not load on ID
  guesswork.
- The agent shell has no sudo credentials (sudo's timestamp is bound to the
  user's TTY). Pre-flight everything that needs no root (user-space build,
  `modinfo`, `bash -n`), then hand over ONE idempotent root script (`mkdir -p`
  before multi-source copies, tolerant of prior partial runs), and verify its
  result afterwards via `journalctl -k` / `dkms status` — never assume a
  re-run succeeded.

## Procedure

1. Confirm what the system sees
   - `lspci -nnk` — `-k` prints "Kernel driver in use"; its absence = unbound
   - `lsusb`, `ip -br link`, `rfkill list`; `journalctl -k -b 0 | grep <slot>`
     for enumeration lines (proves the card is electrically alive)
   - Unbound confirmation: no `driver` symlink under
     `/sys/bus/pci/devices/<slot>/`; read `.../modalias` for the raw IDs
2. Check in-kernel coverage: `grep <id-hex> /lib/modules/$(uname -r)/modules.alias`.
   No match + live device = an out-of-tree driver is required.
3. Identify unknown vendor:device — local pci.ids/usb.ids miss exotic vendors
   and general web search on the quoted ID returns noise. Query GitHub directly:
   `curl -s 'https://api.github.com/search/issues?q="<vendor>:<device>"'` —
   community issue titles almost always name the chip family. Search BOTH
   vendor IDs in `vendor:device` form: dual-VID devices (e.g. AIC enumerates
   `a69c` before firmware load, `368b` after) split discussion and support
   across the two. A repo hit under the other VID means the chip IS supported
   and only the local USB/PCI ID table needs a one-line addition copying the
   matching entry — do not conclude "unsupported" or hunt another driver on a
   VID mismatch alone.
   Before adding that line, confirm the PID's ROLE: a bare-VID PID can be a
   Boot-ROM/loader state, not a runtime state. Wrong-stage binding (runtime
   WLAN driver on a loader PID) uploads firmware cleanly, then dies on the
   first LMAC control message (`failed with error -110`, no netdev). Give the
   PID to the firmware-loader module instead and let the device re-enumerate
   into its runtime PID. Decide from the upstream tracker for that PID, the
   Windows INF's module assignment, or the descriptor (2 bulk EPs, no message
   EP = loader transport).
   Do the whole audit through api.github.com — it serves raw file contents
   (`Accept: application/vnd.github.raw`), PR diffs (`Accept:
   application/vnd.github.v3.diff`), and the full source tree
   (`/repos/<owner>/<repo>/tarball/<ref>`), so the identify → audit → fetch
   workflow works unchanged on hosts where github.com:443 (git clone, web)
   hangs or times out.
4. Choose the driver source: require a repo naming the exact device ID; read its
   provenance (UPSTREAM.md), commit recency, and open issues — reject anything
   whose tested-platforms list does not resemble this host (multi-socket x86_64
   is commonly untested for embedded-origin vendor drivers).
5. Preflight: `linux-headers-$(uname -r)`, gcc, make, dkms; `iw` + `nmcli` for
   Wi-Fi verification later.
6. Build as regular user with `make -j`; `modinfo` the .ko (see standing rules).
7. Install firmware named in `modinfo` `firmware:` lines under `/lib/firmware/...`
   exactly as the repo documents; back up the directory if it already exists.
   When a chip variant needs its own firmware image, prefer a community
   fork's `fw/` tree over harvesting the vendor's Windows installer — but
   verify the blob's sha256 against a published extraction hash first
   (forks repack vendor binaries; confirm nothing was substituted). If the
   vendor package is the only source, confirm its INF hardware IDs match
   the transport before extracting — vendor download pages ship the wrong
   transport's driver (PCIe INF inside a USB dongle's package) often
   enough to waste a full extraction cycle.
8. DKMS so kernel updates rebuild it: `dkms add <src>`, then `dkms build -m <n>
   -v <v> -k $(uname -r)` and `dkms install ...`. If `dkms status` reports a bad
   conf (missing PACKAGE_NAME), the copied source tree is damaged: `rm -rf
   /var/lib/dkms/<name>` (and the `/usr/src/<name>-<ver>` tree), re-add, then
   `depmod -a`.
   depmod failing with `Invalid argument` on a `*.ko.zst` under `updates/`
   = 0-byte module residue from an earlier aborted/crashed install: delete
   the `find /lib/modules/$(uname -r)/updates -name '*.ko*' -size 0` hits
   before retrying. DKMS installs compressed `.ko.zst`; `modinfo` reads it
   but `insmod` cannot — decompress to a temp dir for guarded manual loads
   (respect inter-module load order).
9. Load manually (`modprobe <module>`), verify `lspci -nnk -d <id>` now shows
   "Kernel driver in use", then `iw dev` / `nmcli device wifi list`.

## References

- references/panic-forensics.md — reconstructing a crash that left no logs
  (0-byte-file forensics; panic vs watchdog reset vs OOM decision table)
- references/exotic-wifi-chips.md — known chip families and driver repos,
  including the host-specific blacklist warning for this server's Wi-Fi card
