#!/bin/bash
# Bulk-decompress all *.gz under a directory tree. Resume-safe and flock-guarded:
# reruns skip files already marked OK in the log and overwrite partial outputs.
# Usage: bulk_gunzip.sh <ROOT_DIR> [keep|delete]   (default: keep — archives stay on disk)
# Logs: ./gunzip_bulk.log + ./gunzip_bulk_summary.txt (override with LOG=/path SUM=/path)
set -u
ROOT=${1:?usage: bulk_gunzip.sh <ROOT_DIR> [keep|delete]}
MODE=${2:-keep}
LOG=${LOG:-$PWD/gunzip_bulk.log}
SUM=${SUM:-$PWD/gunzip_bulk_summary.txt}
LOCK=$LOG.lock

exec 9>"$LOCK"
if ! flock -n 9; then
  echo "another instance is running (lock: $LOCK) — exiting"
  exit 0
fi

OPTS="-dkf"
[ "$MODE" = delete ] && OPTS="-df"

rot=$(cat /sys/block/sda/queue/rotational 2>/dev/null || echo 1)
if [ "$rot" = 1 ]; then NP=1; PP=6; else NP=4; PP=4; fi
echo "=== run start=$(date -Is) root=$ROOT mode=$MODE ===" >> "$LOG"
export LOG

find "$ROOT" -type f -name '*.gz' -print0 |
xargs -0 -n1 -P "$NP" bash -c '
  f="$1"; out="${f%.gz}"
  if grep -qF "OK   $out" "$LOG" 2>/dev/null; then
    echo "SKIP $out"
  elif pigz '"$OPTS"' -p '"$PP"' "$f" && [ -s "$out" ]; then
    echo "OK   $out"
  else
    echo "FAIL $f"
  fi
' _ >> "$LOG" 2>&1

{
  echo "=== summary $(date -Is) ==="
  n_gz=$(find "$ROOT" -type f -name '*.gz' | wc -l)
  echo "gz_files=$n_gz  ok=$(grep -c '^OK' "$LOG" || true)  skipped=$(grep -c '^SKIP' "$LOG" || true)  failed=$(grep -c '^FAIL' "$LOG" || true)"
  missing=0
  while IFS= read -r -d '' f; do
    out="${f%.gz}"
    [ -s "$out" ] || { echo "MISSING-OUTPUT $out"; missing=$((missing+1)); }
  done < <(find "$ROOT" -type f -name '*.gz' -print0)
  echo "missing_outputs=$missing"
  if command -v samtools >/dev/null 2>&1; then
    find "$ROOT" -type f -name '*.bam' -print0 | xargs -0 samtools quickcheck -v \
      && echo "samtools_quickcheck=PASS" || echo "samtools_quickcheck=FAIL"
  else
    echo "samtools_quickcheck=SKIPPED (no samtools)"
  fi
  df -h "$ROOT" | sed 's/^/  /'
  echo "failures:"
  grep -h '^FAIL\|^MISSING' "$LOG" | sort -u | sed 's/^/  /'
  echo "done=$(date -Is)"
} | tee "$SUM"

if grep -qE '^(FAIL|MISSING)' "$LOG" 2>/dev/null || grep -qE '^MISSING' "$SUM" 2>/dev/null; then
  echo "RESULT: FAILED"
  exit 1
fi
echo "RESULT: ALL OK"
exit 0
