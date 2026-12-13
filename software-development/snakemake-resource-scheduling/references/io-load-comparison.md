# Comparing disk IO across runs (sar-based)

Use when asked whether a scheduling/IO change improved (or worsened) disk
load versus a previous run. Numbers must come from system history, not from
the workflow's own bookkeeping.

## Procedure

1. Determine each run's window: `run_summary.json` has `finished_at` and
   `makespan_s` (start = finished_at − makespan); fall back to orchestrator
   log timestamps.
2. Extract per-device history:
   `sar -dp -f /var/log/sysstat/saDD -s HH:MM:SS -e HH:MM:SS`.
   The binary `saDD` for the current day exists intraday; the text `sarDD`
   file is only written at day end — always read `saDD`. Column layout
   (sysstat, device name LAST): `time tps rkB/s wkB/s dkB/s areq-sz aqu-sz
   await %util DEV`. Header labels are locale-dependent (e.g. `HH时MM分SS秒`),
   so read the header line first and derive positions from it instead of
   hard-coding labels.
3. Per window and per device compute avg/p90/max of (rkB/s + wkB/s)/1024,
   %util, await. Also print the per-point series: a properly capped run shows
   flat-topped bursts at the budget value; an uncapped one shows multi-interval
   plateaus far above it.
4. Report per-device numbers side by side before any verdict.

## Attribution checklist (run before crediting any change)

- **tmp device relocation**: job temp writes dominate many pipelines' IO. If
  tmp_dir moved to another device between runs, the measured device's relief
  is relocation, not throttling — check the OTHER device's series in the same
  windows and say so.
- **Phase mix and input size**: compare windows covering the same pipeline
  phases, normalize per GB of input; a shorter/lighter window is not a win.
- **Unrelated host jobs** in the window (other users, other workflows).
- Benchmark TSVs' `io_in`/`io_out` count only process direct IO (page-cache
  traffic excluded) — orders of magnitude below actual disk totals. Never use
  them for disk-load claims; use sar.

## Reconstructing job concurrency

- `.snakemake/metadata` stores per-job `starttime`/`endtime` (epoch floats),
  but records get overwritten across attempts and can show negative durations
  (end before start). Treat metadata-derived concurrency as order-of-magnitude
  only.
- Cross-check with live snapshots (`pidstat -d`, `pgrep -c <tool>`) while the
  run is active, and with benchmark row counts. A concurrency claim needs at
  least two agreeing sources.
- To test a scheduling hypothesis about concurrency, prefer the deterministic
  probe (`scripts/resource_packing_probe.py`) over reconstruction from logs.
