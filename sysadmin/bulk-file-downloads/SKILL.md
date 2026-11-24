---
name: bulk-file-downloads
description: Use when bulk-downloading files. Check size and magic.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [download, bulk, proxy, verification, assets, curl]
    related_skills: [gated-network-egress, ngs-data-download, blocked-page-recovery]
---

# Bulk File Downloads

## When to Use

- Batch-downloading many remote files into a local folder: vault note images,
  asset packs, dataset shards, model files, scraped media.
- A bulk download "finished" but files won't open / images show as broken.
- Any loop of curl/wget/requests over N URLs, especially through a proxy.
- Building a local reference library from web pages/documents (legal texts,
  standards, reports) — see "Web pages and documents" below.

Single-file downloads rarely need this. The failure class here is **batch
downloads that report success while writing garbage**.

## Core rule: exit codes and filenames prove nothing

curl creates the output file before the body arrives and exits 0 on an empty
body (HTTP errors aside). Through a proxy or rate-limited host, a parallel
batch can produce N correctly-named files, all 0 bytes, with zero error output
— the batch *looks* complete (2026-11 verified: 85/85 files 0 bytes via
`xargs -P 8 … curl -x http://127.0.0.1:7897 -O --output-dir`, while
single-file curl through the same proxy returned 200 + valid PNG).

**Every bulk download must end with a three-point verification, in code:**

1. file count == URL count (dedupe URLs first; a repeated URL is one file,
   two references — count embeds, not URLs),
2. every file size > 0,
3. magic bytes per expected type (`\x89PNG\r\n\x1a\n`, JPEG `\xff\xd8\xff`,
   GIF87a/GIF89a, ZIP `PK\x03\x04`, gzip `\x1f\x8b`) — `file` output or an
   8-byte header read in Python.

Then `find <dir> -size 0 -delete` (and delete magic-byte failures) and retry
ONLY the missing names. Retry on the **verified working path: sequential
single-file fetches** (one curl per URL with explicit `-o <name>`). Low
parallelism (`-P 2–3`, `--fail --retry 2`) is plausible but unverified — when
you try it, verify with the same three checks before believing it.

## Through proxies / filtered networks

- GFW'd hosts (raw.githubusercontent.com etc.) on this user's machines go
  through the local HTTP proxy (`curl -x http://127.0.0.1:7897`; the port is
  per-host — see `~/.bashrc` `proxy_on` or ask). Direct fetch hangs/times out.
- Parallelism through a small local proxy is the prime suspect for silent
  empty bodies: proxy stalls, per-connection limits, or upstream rate limits.
  Serialize when a batch misbehaves before blaming the URL set.
- Verify the FIRST file before launching the batch — one cheap probe catches
  wrong URL shapes / 404-on-everything / proxy misconfig before you spawn 87
  fetches. For relative-path references (e.g. `img/foo.png` in a cloned repo),
  resolve against the upstream repo layout (check `blob/master/<dir>/` paths)
  rather than guessing once.

## Web pages and documents (HTML → markdown)

When saving web pages / official documents into a local reference library
(legal texts, standards, reports) and `web_extract`/search backends fail or
hit their quota, curl the page directly (gov/news pages usually serve fine
with a browser UA) and convert locally — pip install html2text, then
`h = html2text.HTML2Text(); h.body_width = 0; h.ignore_links = True;
h.ignore_images = True`, and collapse 3+ blank lines with `re.sub(r'\n{3,}',
'\n\n', txt)`.

- html2text keeps site nav/menus — trim junk by anchoring at the article
  title and cutting trailing promo blocks (责任编辑 / 相关推荐 / APP promo).
- Add a provenance header to every saved file: source URL + download date +
  one-line description (user requires traceable sources).
- Verify like binary downloads: size sanity + key-string checks (e.g. the
  article numbers you expect are actually present), `file` + `%PDF` magic +
  page count for PDFs. A 200 response can still be an SPA shell (some
  gov databases return the JS app HTML to curl) — confirm the body holds
  the real text before saving.

## Execution discipline

Run long batches as `terminal(background=true, notify_on_complete=True)`.
A foreground command that exceeds the tool's time cap (600s) does not just
time out quietly — it triggers a workflow-halting safety block ("timed out
without user response") that freezes ALL further work until the user
re-approves. A 3-minute batch can serially become a 10-minute stall; just put
it in the background from the start and keep working.

## Verification (deliverable bar)

Before reporting a bulk download done: run the three-point check over the
final set, report `N expected / N verified`, and list any URL that could not
be fetched (leave its reference in place; never substitute a placeholder
image or silently drop the reference).
