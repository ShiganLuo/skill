#!/usr/bin/env python3
"""seg_fetch.py URL DEST EXPECTED_SIZE [NSEG]

分段并行下载大文件, 支持断点续传(每段独立), 下载完成后校验总大小,
校验通过才原子替换到 DEST。段文件保存在 DEST 同目录 <DEST>.segN。
"""
import os
import sys
import time
import shutil
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

RETRIES = 10


def fetch_range(url, path, start, end):
    """下载 [start,end](含端点) 到 path, 自动续传已下载部分。"""
    want = end - start + 1
    last_err = None
    for attempt in range(RETRIES):
        try:
            have = os.path.getsize(path) if os.path.exists(path) else 0
            if have > want:                       # 异常残留, 重来
                os.remove(path)
                have = 0
            if have == want:
                return
            req = urllib.request.Request(
                url, headers={"Range": f"bytes={start + have}-{end}"})
            with urllib.request.urlopen(req, timeout=120) as r:
                if have and r.status != 206:      # 服务器没按 Range 响应
                    os.remove(path)
                    have = 0
                mode = "ab" if have else "wb"
                with open(path, mode) as f:
                    while True:
                        chunk = r.read(1 << 20)
                        if not chunk:
                            break
                        f.write(chunk)
            if os.path.getsize(path) == want:
                return
            last_err = f"size mismatch {os.path.getsize(path)} != {want}"
        except Exception as e:                    # noqa: BLE001
            last_err = e
        time.sleep(min(30, 2 * (attempt + 1)))
    raise RuntimeError(f"segment {start}-{end} failed: {last_err}")


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    url, dest = sys.argv[1], sys.argv[2]
    expected = int(sys.argv[3])
    nseg = int(sys.argv[4]) if len(sys.argv) > 4 else 8

    seg_len = math_ceil(expected, nseg)
    ranges = []
    for i in range(nseg):
        s = i * seg_len
        e = min(s + seg_len - 1, expected - 1)
        if s <= e:
            ranges.append((s, e))

    segs = [f"{dest}.seg{i}" for i in range(len(ranges))]
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=len(ranges)) as ex:
        futs = {ex.submit(fetch_range, url, segs[i], s, e): (i, s, e)
                for i, (s, e) in enumerate(ranges)}
        for fut in as_completed(futs):
            i, s, e = futs[fut]
            fut.result()                          # 异常即抛出
            print(f"segment {i} [{s}-{e}] done  t={time.time()-t0:.0f}s",
                  flush=True)

    # 拼接并校验总大小
    tmp = f"{dest}.merged"
    with open(tmp, "wb") as out:
        for seg in segs:
            with open(seg, "rb") as inp:
                shutil.copyfileobj(inp, out, 1 << 22)
    actual = os.path.getsize(tmp)
    if actual != expected:
        os.remove(tmp)
        sys.exit(f"FAIL: merged size {actual} != expected {expected}")
    os.replace(tmp, dest)
    for seg in segs:
        os.remove(seg)
    print(f"OK: {dest}  size={actual}  ({time.time()-t0:.0f}s)")


def math_ceil(a, b):
    return -(-a // b)


if __name__ == "__main__":
    main()
