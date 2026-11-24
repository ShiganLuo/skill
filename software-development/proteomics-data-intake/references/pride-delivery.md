# PRIDE Delivery: Manifest, API, Download, Naming

## Manifest format

PRIDE bulk-download TSVs (`*_download.tsv`) are the authoritative inventory:
columns `fileName  fileType  fileSizeBytes  url`. `fileSizeBytes` is the
ground truth for integrity — it matches the server `Content-Length`.
Always audit the whole directory against it before and after any repair.

## Archive API quirks

- File listing works at
  `https://www.ebi.ac.uk/pride/ws/archive/v2/projects/<ACC>/files`
  (per-file JSON: fileName, fileSizeBytes, fileCategory, FTP/Aspera URLs).
  The `files/byProject?accession=<ACC>` variant returns an EMPTY body —
  don't conclude the deposit has no files from that one.
- The `checksum` field is empty for most deposits. Verification chain is
  exact byte size vs manifest + authoritative parse; do not block on MD5s.
- Download URL layout:
  `https://ftp.pride.ebi.ac.uk/pride/data/archive/<yyyy>/<mm>/<PXD>/<file>`.

## Download performance

- Single HTTPS connections from `ftp.pride.ebi.ac.uk` are throttled to a
  few hundred KB/s. The server sends `Accept-Ranges: bytes`; 8 parallel
  Range segments run ~10x faster (observed 0.39 vs 4.3 MB/s).
- Segment downloads need the per-segment expected length checked before
  merge, and the merged size checked before the file is put in place —
  `scripts/seg_fetch.py` does both plus per-segment resume.

## Decoding delivery filenames

Vendor run names encode the experiment design (example:
`52302_1_EXP_1011_hs_TMT16_prof_plex2_250ng_F25.raw`):

| Token | Meaning |
|---|---|
| `TMT16` / `TMTpro` | isobaric reporter-ion labeling quant (16 channels); `iTRAQ` likewise; `SILAC`/`label-free`/none = other quant modes |
| `prof` | MS1 acquired in profile mode |
| `plex<N>` | labeling-group index — a multi-plex experiment has several plexes needing inter-plex normalization/batch correction |
| `250ng` | injection amount |
| `F<NN>` | high-pH reverse-phase fraction number; one raw per fraction |
| `.pepXML` sidecar | search results derived from a converted copy — proves the upstream raw was intact at delivery time |
