# Scientific File Integrity (binary MS / instrument formats)

Instrument formats (Thermo .raw, Bruker .d, mzML, vendor databases) have no
plain-text error surface. Validate them structurally before blaming a
pipeline. A file can be complete at the filesystem level and still be
truncated or corrupt at the format level.

## Validation ladder (cheapest first)

0. **Delivery manifest sizes.** When the delivery manifest lists per-file
   byte sizes (PRIDE download TSVs do), compare every file first — a
   mismatch is instant proof of truncation and gives the exact missing-byte
   count. Nothing cheaper proves a bad transfer.
1. **Parser metadata-only mode.** Most converters read just the header/index
   in a metadata mode and exit in seconds — use it to batch-test a whole
   directory. For Thermo .raw:
   ```bash
   apptainer exec --bind <data roots> <openms.sif> \
     ThermoRawFileParser -i <file>.raw -m 1 -c /tmp/meta.txt -o /tmp
   ```
   Nonzero exit + "RAW file cannot be processed ... RawFileLoader" = broken
   file. Batch all siblings in one loop and count errors per file; treat any
   nonzero as needing replacement.
2. **Compare structure against known-good siblings.** Intact files of one
   format share a recognizable head AND a trailer (Thermo .raw: "Finnigan"
   UTF-16 header at offset 2, a padded trailer block ending in `32 00 ...`;
   the tail is mostly zero padding). A file whose last bytes are raw numeric
   data with no trailer is TRUNCATED mid-stream — the common signature of an
   interrupted copy/transfer. `xxd -s -256` on 2-3 good files plus the
   suspect is usually enough to see the pattern.
3. **Rule out the disk, then stop there.** `dd if=<file> of=/dev/null bs=4M`
   clean means readable — NOT intact. Corruption baked in at transfer time
   reads back perfectly; only steps 1-2 catch it. Never spend cycles on
   bad-block scans once a parser rejects a file that reads cleanly.

## Diagnosis rules

- Corrupt files cluster at the START of a copy batch when the transfer was
  interrupted mid-way (later files are fine), or wherever rsync/scp
  restarted. Always test ALL siblings, not just the one that errored — the
  failing job is scheduling order, not the full damage list.
- If 2+ files from one transfer are truncated, assume the transfer is at
  fault and re-fetch from the delivery manifest URLs (verify byte sizes
  before swapping in); do not attempt in-place file repair. The re-download
  workflow lives in the `proteomics-data-intake` skill.
- pepXML/search-result sidecars prove the ORIGINAL upstream file was fine
  once — the local copy is what broke. Cite them to the data provider as
  evidence for re-delivery.
- Vendor parser errors (e.g. `RawFileLoader`) carry no detail. Reproduce
  outside the workflow first (same container, direct invocation, exit code
  checked) to prove the file is the cause, not the rule's environment.
- indexed mzML must carry `<indexListOffset>` near EOF. A pwiz/OpenMS
  `IndexedMzMLDecoder::findIndexListOffset ... Maybe this is not a
  indexedMzML` error means the last 1023 bytes lack it: truncated transfer
  (most common), a plain non-indexed mzML, gzip/pipe input the parser cannot
  seek, or trailing junk after `</indexedmzML>`. Check `tail -c 200` for the
  closing tag; regenerate with msconvert when the source is genuinely plain.
- mzML `<binary>` payloads are base64-encoded number arrays, usually
  zlib/numpress-compressed. Pasted next to an error they look like noise;
  they are file content, not error text — decode + decompress only when
  checking array contents, never to understand the error message.
