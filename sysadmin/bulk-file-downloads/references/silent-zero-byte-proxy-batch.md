# Silent zero-byte proxy batch — verified reproduction (2026-11)

Task context: localizing 87 external course-note images from
`raw.githubusercontent.com` (GFW'd; direct curl times out with 0 bytes,
exit 28) through the local proxy `127.0.0.1:7897`.

## What happened

```bash
# attempt 1 — parallel batch, looks perfectly fine
cat urls.txt | xargs -P 8 -I{} curl -sS -m 60 -x http://127.0.0.1:7897 \
    -O --output-dir imgs {}
# result: 86 files created, correct remote basenames, ALL 0 bytes,
# no error output from curl or xargs
```

Verified observations (each actually checked, not inferred):

- 85/85 external files: size 0, empty header read in Python.
- Same proxy, single file, immediately before the batch:
  `curl -sS -m 15 -x http://127.0.0.1:7897 -o t.png <url>` → HTTP 200,
  `file` = "PNG image data, 300 x 128" — so the proxy and URLs were fine.
- 2 relative-path images (`img/cnn-backprop-*.png`) fetched sequentially
  from the upstream repo layout
  (`raw.githubusercontent.com/<owner>/<repo>/master/deep-learning/img/…`)
  → 200 + valid PNGs. Sequential path works.

NOT verified (do not cite as working): the low-parallelism retry
(`xargs -P 3 … --fail --retry 2`) — it was interrupted by a foreground
timeout safety block mid-run. The honest retry path is sequential
single-file fetches.

## Verification snippet that caught it

```python
bad = [f for f in os.listdir('imgs')
       if os.path.getsize('imgs/'+f) == 0
       or open('imgs/'+f,'rb').read(8) != b'\x89PNG\r\n\x1a\n']
assert not bad, bad
```

## Foreground-timeout side finding

The batch+verify retry was one foreground `terminal()` command with
timeout 600; slow proxy fetches overran it and the harness raised a
workflow-halting safety block ("Command timed out without user response").
Long bulk fetches must start as background processes
(`background=true, notify_on_complete=True`).
