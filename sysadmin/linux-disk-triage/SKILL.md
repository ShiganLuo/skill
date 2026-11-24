---
name: linux-disk-triage
description: Use when mount fails or a disk needs format/SMART triage.
version: 1.0.0
author: hermes-curator
license: MIT
metadata:
  hermes:
    tags: [linux, disk, mount, filesystem, exfat, smart, storage]
    related_skills: [linux-hardware-drivers]
---

# Linux disk & filesystem triage (no-sudo host)

## When to use

- `mount` fails with the generic wrong-fs-type / bad-superblock error
- A new disk must be formatted, mounted, or given an fstab entry
- A disk health check (SMART) is requested, or a disk behaves suspiciously
- `chmod`/`chown` on a mounted volume has no visible effect

## Standing rules (this host)

- The agent shell has no passwordless sudo, but the user is in the docker
  group: `docker run --rm -i --privileged -v /dev:/dev alpine sh -s` is the
  channel for anything needing block-device reads. Keep every probe
  READ-ONLY (`dd if=... | od`, never `of=`). This container pattern is the
  standing sudo replacement for disk work.
- Destructive disk commands (mkfs.*, badblocks -w, dd of=/dev/sdX) are on
  the agent hardline blocklist: drive the diagnosis to read-only certainty,
  then hand the user ONE paste-ready command block and verify afterwards
  via `blkid`/`findmnt` — a format the agent did not watch finish is
  unverified; never report it as done.
- Confirm the target is the DATA partition before anything else: a 16M
  `Microsoft reserved partition` beside a huge `Basic data partition` means
  the data partition is the other one; the MSR never mounts and every
  attempt on it fails identically.

## Procedure: mount failure

1. Establish what the kernel sees: `lsblk -f`, `findmnt -T <path>`,
   `udevadm info -q all -n <part> | grep ID_FS`, and
   `journalctl -k -b | grep -iE "<dev>|superblock|i/o error"`.
   Empty `ID_FS_TYPE` = no recognizable filesystem IN the partition — the
   partition table can still be perfectly intact.
2. Separate "never formatted" from "corrupted" with read-only sector
   probes (docker channel above) BEFORE anyone talks fsck or recovery:
   - partition sector 0 (NTFS boot sector) and the LAST sector (NTFS backup
     boot sector) — both zero = no NTFS ever lived there
   - partition offset 1024..1088 (ext2/3/4 superblock; magic 0xEF53 at +56)
   - `strings` over the first MBs for magics: NTFS, XFSB, _BHRfS_M,
     LABELONE, FAT, exfat, LUKS
   - spot-read deep offsets (e.g. 1/10/100/1000/6000/12000 GB) and count
     nonzero bytes; zero samples across the whole span = zeroed
   An all-zero partition under a healthy GPT (often the Windows-style
   MSR + data layout) was initialized but NEVER formatted: there is
   nothing to fsck, mount with other options, or recover — go straight to
   formatting.
3. Zero I/O errors in the kernel log during those reads plus a readable
   GPT = bridge and disk are fine; do not chase hardware.

## Procedure: format and mount setup

- The host may lack the mkfs tool (no mkfs.exfat on default Ubuntu): either
  `sudo apt install exfatprogs` or `apk add exfatprogs` inside the same
  privileged alpine — the command is the USER's to run (standing rule).
- After formatting: `blkid /dev/<part>` (exFAT UUID is the short XXXX-XXXX
  form), optional `fsck.exfat -n`, then mount and confirm via `findmnt`.
- fstab entries only on explicit request — this user runs USB-attached data
  disks without auto-mount. When asked, mirror the shape of the existing
  data-disk entries (`nosuid,nodev,nofail,x-gvfs-show`).

## exFAT specifics (and other permission-less filesystems)

- exFAT/vfat store no POSIX bits: `chmod`/`chown` are silent no-ops. The
  displayed rwx bits are synthesized at mount time from
  `uid=,gid=,fmask=,dmask=` — to "change permissions", remount with
  different options, never `chmod -R`.
- uid=1000,gid=1000 makes the user the owner; fmask/dmask 0022 -> dirs 755
  / files 644; umask=0000 -> drwxrwxrwx / -rw-rw-rw-. Files never carry x
  (exFAT has no execute bit) — expected, not a failure.
- The kernel exfat module is present on 7.0.0-38-generic: plain
  `mount -t exfat`, no fuse needed.

## Procedure: SMART health check

- Same docker channel; switch apk to the TUNA mirror first —
  `sed -i 's#https://dl-cdn.alpinelinux.org#https://mirrors.tuna.tsinghua.edu.cn#g' /etc/apk/repositories`
  (dl-cdn TLS index fetches fail intermittently from this host) — then
  `apk add smartmontools` and run `smartctl`. SAT auto-detects through the
  UNITEK RTL9201R USB bridge; plain invocation works, no `-d sat` needed.
- Clean-disk verdict table: Reallocated_Sector_Ct, Current_Pending_Sector,
  Offline_Uncorrectable, Reallocated_Event_Count, UDMA_CRC_Error_Count all
  RAW 0; Helium_Condition_Lower/Upper at 100 on helium drives (MG08
  family); Power_On_Hours separates new from fielded disks.
- SMART is history, not surface proof: before important data lands on a
  fresh disk, offer `smartctl -t long` (~17 h for 14 TB) or destructive
  `badblocks -w` (days, wipes) — the user may reasonably decline.
