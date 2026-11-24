#!/usr/bin/env python3
"""Parallel range downloader (resume-safe) for large HTTP files.

Single-stream downloads from international hosts often run at a few hundred
KB/s; fetching N byte ranges concurrently into a preallocated file is
typically 10-20x faster and survives per-chunk retries.

Usage:
    python parallel_download.py <url> <out> [threads=16]
"""
import os
import sys
import threading
import urllib.request


def head_len(url: str) -> int:
    req = urllib.request.Request(url, method="HEAD")
    with urllib.request.urlopen(req, timeout=60) as r:
        return int(r.headers["Content-Length"])


def fetch(url: str, start: int, end: int, out: str, retries: int = 10) -> None:
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"Range": f"bytes={start}-{end}"})
            with urllib.request.urlopen(req, timeout=600) as r, open(out, "r+b") as f:
                f.seek(start)
                while True:
                    chunk = r.read(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk)
            return
        except Exception as e:  # noqa: BLE001 - retry any transient network error
            print(f"[retry {attempt + 1}] {start}-{end}: {e}", file=sys.stderr)
    raise RuntimeError(f"chunk failed: {start}-{end}")


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    url, out = sys.argv[1], sys.argv[2]
    n_threads = int(sys.argv[3]) if len(sys.argv) > 3 else 16

    total = head_len(url)
    size = os.path.getsize(out) if os.path.exists(out) else 0
    if size != total:
        with open(out, "wb") as f:
            f.truncate(total)  # preallocate; content is written by the chunks
    step = total // n_threads
    threads = []
    for i in range(n_threads):
        start = i * step
        end = start + step - 1 if i < n_threads - 1 else total - 1
        t = threading.Thread(target=fetch, args=(url, start, end, out))
        t.start()
        threads.append(t)
    for t in threads:
        t.join()
    print(f"done: {out} ({total} bytes)")  # callers chain on this marker


if __name__ == "__main__":
    main()
