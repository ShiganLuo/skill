# Worked Example: 153G rsync at 1 MB/s (2026-11-02)

User question: `rsync -avzh -r RNAseq_Exome_E14-KSR-TLSC_20250212/ luosg@172.29.152.92:/data/16T/Data`
为什么上传速度非常慢，"在那个硬盘启动 hermes 也会报错"，以前很快。

## Measurements taken (in order)

1. **Confirm it's transferring** — local rsync PID 168855 alive; sampled
   `/proc/168855/io` rchar delta: 18 MB / 15 s = **1 MB/s**; re-sampled 60 s:
   **1 MB/s** (two independent samples agree).
2. **Remote twin** — `rsync --server` PID 489313: rchar≈wchar≈**8.1 GB** over
   etime 1h55m ≈ 1.17 MB/s (matches local). Destination top-level dir looked
   "not created" but `ls /data/16T/Data` showed subdirs updated today —
   trailing-slash source merged into existing dir (see SKILL Step 0).
3. **Source disk** — `findmnt -T <src>` → fuseblk (exFAT USB, /dev/sda1);
   `dd` of a .fq.gz: **88 MB/s** → source ruled out.
4. **Network ceiling** — `timeout 120 dd if=/dev/zero bs=1M count=500 |
   timeout 120 ssh ... 'cat > /dev/null'`: timed out → **<4.2 MB/s** while
   rsync was also running (floor, includes competition).
5. **Link quality** — ping target: **10% loss, 106ms avg, mdev 69ms** (LAN
   expectation <5ms/0%); ping gateway: 25ms avg, mdev 31ms. `ip -br link`:
   **enp3s0 NO-CARRIER** (wired unplugged — traffic on 2.4GHz WiFi channel 1,
   12+ competing SSIDs at signal 75-100, `Power save: on`, signal -31 dBm,
   tx 229 MBit/s nominal).
6. **Destination disk** — `iostat -x`: /dev/sda **%util 99.95%**, w_await
   ~95ms, r_await ~200ms, aqu-sz ~8. Culprits via `ps --sort=-%cpu`: two
   `fiberseq_track.py` (96% CPU each, 2h49m) + 4 `samtools view` (37% each) —
   the user's own pipeline writing ~100 MB/s. 160 cores, load 12 (CPU fine,
   disk saturated).

## Verdict

- Binding link #1: **network** (<4.2 MB/s ceiling, 10% packet loss) — wired
  NIC NO-CARRIER, everything on congested 2.4GHz WiFi with power save on.
- Binding link #2: **destination HDD** (99.95% util from user's own jobs).
- Source disk fine (88 MB/s). Net result: 1 MB/s; 153G ≈ 35 h remaining.

## "Hermes errors on that disk" — symptom ≠ failure location

`hermes status` on both machines ran fine (exit=0). Grepping logs for the
actual ERROR text showed the real causes:
- Remote `errors.log`: HTTP **429 quota exhausted** ("每周/每日使用上限，
  14:10 重置") + many 300s/420s **tool timeouts** (consistent with the
  saturated disk slowing everything) + MCP discovery warnings.
- Local `errors.log`: Telegram/Weixin gateway **connect timeouts** — same
  root cause as the slow rsync (bad WiFi path to the internet).

None of these is a "startup" failure. Lesson: reproduce the reported symptom,
grep the ERROR lines, quote the actual text — don't diagnose from the user's
paraphrase.

## Fixes delivered (ordered by expected gain)

1. Plug the ethernet cable (enp3s0 NO-CARRIER) — biggest single win.
2. `sudo iw dev wlp4s0 set power_save off`.
3. Let the Fiberseq jobs finish (or nice/ionice them) so the dest HDD frees up.
4. Re-run rsync with `--partial`; drop `-z` (fq.gz already compressed).
5. Hermes 429 clears at the stated reset time; nothing to fix locally.

Self-check commands given to the user: `ip -br link | grep enp3s0`,
`ping -c 20 <target>`, `iostat -x 1 3 | grep sda` on the remote.
