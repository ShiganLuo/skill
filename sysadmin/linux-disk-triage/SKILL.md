---
name: linux-disk-triage
description: Use when a disk won't mount, needs format/SMART, or is loud.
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
- A disk makes knocking/seek noise and the question is working vs failing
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
- The user reviews every paste-ready command before running it: accompany
  each with one line of what it does and whether it touches existing data
  (they will ask what it means and its impact before executing), and explain
  unfamiliar flags (labels, layout options) at hand-off time, not after.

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
   - `dd 1MB | gzip | wc -c` unchanged after gzip = incompressible
     high-entropy residue (abandoned encrypted volume or partial random
     wipe), not a filesystem — count it as nothing to recover
   An all-zero partition under a healthy GPT (often the Windows-style
   MSR + data layout) was initialized but NEVER formatted: there is
   nothing to fsck, mount with other options, or recover — go straight to
   formatting.
3. Zero I/O errors in the kernel log during those reads plus a readable
   GPT = bridge and disk are fine; do not chase hardware.

## Procedure: format and mount setup

- A chained parted one-liner (`mklabel gpt mkpart ... 0% 100%`) can print
  the fstab hint and exit 0 while mkpart never writes a partition entry —
  that hint is not proof a partition exists. Verify the partition node
  (`lsblk`, `/proc/partitions`); if absent, read LBA2 via the docker
  channel: a type GUID there = kernel missed the refresh (`blockdev
  --rereadpt`), all zero = mkpart never landed, rerun it standalone — the
  same command works on retry.
- A partition-table command chain can be rehearsed against a scratch file
  instead of a block device: `truncate -s 10G /tmp/disk.img`, run parted on
  `/tmp/disk.img` (it accepts regular files as a non root user, same binary
  the user runs), then od the image's LBA2 to see what actually got written.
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

## Procedure: disk noise (knocks, loud seeks)

- Partitioning/formatting never causes mechanical noise — only head seeks,
  spin/park cycles and enclosure resonance do. Triage with three reads:
  `/proc/diskstats` twice (write rate), `journalctl -k -b` (I/O errors),
  smartctl counters (next section).
- A fresh large filesystem runs `[ext4lazyinit]` for hours, zeroing the
  whole inode table (the formatter's lazy_itable_init default defers it;
  table ≈ `df -i` total inodes × 256 B, ~125 GB on a 16 TB disk) —
  sustained writes and loud seeks are expected and harmless; done when the
  device's write rate falls to zero. The tables must be written because
  disk residue there reads back as garbage inodes and checksum failures.
- Kernel threads don't show in user-process greps: find the writer via
  bracketed `[ext4lazyinit]`/`[jbd2/<dev>]` in `ps aux` plus diskstats
  deltas, before assuming a stray process.
- Escalate only on: knocking while I/O-idle, Reallocated_Sector_Ct /
  Current_Pending_Sector / Offline_Uncorrectable climbing, or kernel I/O
  errors on the device. Otherwise offer `smartctl -t long` as the surface
  check and leave the disk alone.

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

## Loud new disk after mkfs = lazy inode-table init, not failure

- `mkfs.ext4` defaults to `lazy_itable_init`: it defers zeroing the whole
  inode table (~disk/64 bytes — 125 GB for a 14.6 TiB fs) to first mount.
  The `ext4lazyinit` kernel thread then writes it at a throttled rate
  (`init_itable=N` mount option, ~2-4 MB/s on USB) for many hours. Steady
  seek noise is expected; SMART stays clean. Eager alternative when the fs
  is empty: `mkfs.ext4 -E lazy_itable_init=0,lazy_journal_init=0` (~15 min
  full-speed, quiet afterwards).
- Attribute block writers with ftrace (Alpine has NO blktrace package):
  in the privileged container `mount -t tracefs none /sys/kernel/tracing`,
  filter `events/block/block_rq_issue` with `dev == 8:48`. lazyinit's
  signature: two consecutive `+ 1024`-sector requests (1 MB = one group's
  4096 inodes x 256 B) issued by the `ext4lazyinit` thread; 1 MB of write
  volume equals one group done.
- Do NOT use bg_flags INODE_UNINIT as a progress meter: it is bit 0 (0x01),
  not 0x10, and on kernel 7.x the flag is not cleared as lazyinit proceeds
  (verified: unchanged after `sync`) — disk shows 1 group done while the
  frontier is 46k groups in. Measure progress via ftrace frontier sectors
  or write-volume / 1 MB per group.
- When counting GDT flags via `od`/`awk`, clamp the index range to
  groups*64 bytes: the rounded-up block read yields phantom descriptor rows
  whose zero bytes read as "cleared" groups.
- Host has no disk-group access and no passwordless sudo; raw reads of
  /dev/sdX go through the privileged docker channel. `sync` from there is
  safe and affects the host kernel.
