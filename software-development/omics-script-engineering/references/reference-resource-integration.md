# Reference Resource Integration (download → verify → build → register)

Depth for acquiring external reference resources (population VCFs, germline
resources, PONs, access BEDs) and landing them in `/data/16T/Database/Reference`.
The always-on rules (landing layout, README contents, consumer-level
verification) live in SKILL.md step 10; this file carries the acquisition
workflow, the network fallbacks, and the rebuild recipes.

## Local-first before downloading

Search the existing tree BEFORE fetching anything — the user routinely has the
file already, sometimes under an unexpected name:

```bash
find /data/16T/Database -maxdepth 7 -iname '*<keyword>*' -o -name '*.vcf.gz' -size +100M
```

A "not found online" conclusion is worthless until this ran: a 23 GB mirror
hunt ended with the file already sitting under
`Reference/mouse/GENCODE/GRCm39/germline/` from an earlier download,
half-truncated (which is exactly why the integrity check below comes next).

## Verify integrity BEFORE building on a previously-downloaded file

- Compare byte size against the source `Content-Length` (a 45%-complete file
  looks fine to `ls` and even serves early records).
- Check for the BGZF EOF marker: `bcftools view` warns
  `No BGZF EOF marker; file may be truncated` — TREAT THAT AS FATAL, not noise.
  A truncated bgzip file fails only at the truncation offset, so a build
  pipeline can run 20 minutes before dying with `bgzf_read_block` error.
- Fetch the source `.md5` when published and `md5sum -c` it.

## Network fallbacks that work from this host

- `ftp.ebi.ac.uk`: HTTPS times out at connect, plain HTTP answers — swap the
  scheme before declaring the mirror dead.
- Canonical host dead (DNS NXDOMAIN, e.g. `ftp-mouse.sanger.ac.uk`) does NOT
  mean the data is gone: find the continuation mirror via an institutional
  page (JAX Genetic Diversity Initiative → `ftp.ebi.ac.uk/pub/databases/...`)
  before reporting "no public resource exists".
- Resumable multi-connection fetch: `aria2c -x 8 -s 8 -c -o <out> <url>`
  (server must answer Range requests — probe with
  `curl -s -r 0-100 -o /dev/null -w '%{http_code}'`, expect 206).
- Big downloads go through `terminal(background=true, notify=true)` — they
  survive SSH disconnect AND session exit (the Hermes daemon owns the
  process); only the completion notification is lost if the session closes.

## stderr discipline in build scripts

Redirect every stage's stderr to a log FILE (`2>>build.err`), never
`2>/dev/null` — a multi-stage bcftools pipeline dies invisibly otherwise
(field-list syntax errors, truncation) and the exit code alone says nothing.

## Config placement by semantic ownership

- Assembly-bound resources (population AF libraries, access BEDs, targets)
  → `genome.references.<assembly>.<key>`; they must switch with
  `genome.default`.
- Cohort/lab properties (self-built PON, derived capture regions)
  → `Params.<tool>.<sub>.<key>`; they describe YOUR panel, not the assembly.
- Sample NAMES in config, never resolved paths; rules resolve
  `indir/<sid>/<sid><suffix>.<ext>`.
- When relocating any such key, change ALL layers in one edit: the node.py
  auto-fill (write into the reference block), every module rule that reads
  it (`config["genome"]...`), every subworkflow `*_config` dict that
  forwards the genome block, and BOTH config JSONs (template + any
  materialized raw.json); grep the tree for the old `Params...<key>` read
  to catch consumers you did not know about.

## Known resource landscape (checked from this host)

- COSMIC mutational signature matrices (SBS/DBS/ID/CN, v1–v3.6): do NOT
  route through the registration-gated website — the complete per-build set
  ships inside the SigProfilerAssignment wheel:
  `pip download --no-deps SigProfilerAssignment -d <dir>`, unzip
  `SigProfilerAssignment/data/Reference_Signatures/` (GRCh37, GRCh38, mm9,
  mm10, mm39, rn6, rn7; each build has `COSMIC_v3.x_SBS_<build>.txt` plus
  `_exome` variants that are opportunity-normalized for capture territory —
  WES data must use those). Acceptance: 96 context rows in COSMIC order,
  columns sum to 1.0 per signature. General tactic: reference data that a
  download site gates behind registration is often bundled inside the
  ecosystem tool's wheel/sdist — check `pip download --no-deps` + archive
  listing before creating an account or asking the user to fetch manually.
- Human gnomAD af-only (GRCh38):
  `https://storage.googleapis.com/gatk-best-practices/somatic-hg38/af-only-gnomad.hg38.vcf.gz`
  (+ .tbi) — Broad's Mutect2-companion subset of gnomAD, real AF. The full
  gnomAD sites VCFs are per-chromosome and ~800 GB; don't fetch those for
  germline-resource use.
- Mouse germline (GRCm39): Sanger MGP REL-2112-v8, 52 inbred strains with
  per-row AC/AN (AN=104) already computed — mirror
  `http://ftp.ebi.ac.uk/pub/databases/mousegenomes/REL-2112-v8-SNPs_Indels/`
  (snps 23.3 GB, indels 5.6 GB). Pure germline (inbred strains, normal
  tissue). Ensembl's `mus_musculus.vcf.gz` is an EVA aggregation WITHOUT
  population AF — only usable as a known-sites list with an AF placeholder.
- NCBI dbSNP `mouse_10090` VCF: build 150 (2017), GRCm38, no AF — older than
  both above and coordinate-shifted; no added value for GRCm39 work.

## Rebuild recipes

### af-only resource from a genotype VCF (any species)

awk rewrite, streaming, no bcftools-annotate field-list fragility:

- keep `##INFO=<ID=AC,` and `ID=AN,` headers, DROP all other ##INFO and all
  ##FORMAT headers;
- on `#CHROM` print an AF INFO header line, then only the first 8 fields
  (truncate FORMAT + sample columns);
- data rows: rename contigs to the reference .fai naming (Ensembl `1/X/MT` →
  `chr1/chrX/chrM`), drop rows whose renamed contig is not in the .fai,
  recompute `AF=AC/AN` per ALT allele (total AC when the AC list ≠ ALT list),
  print only 8 columns — an emptied FORMAT column (`$9=""`) is a parse error.

Then `bcftools sort -Oz` (inputs must be sorted; concat snps+indels with
`bcftools concat -a`) and `tabix -p vcf`.

Caveat: `bcftools index -n <file>` FAILS on a freshly-written unindexed
vcf.gz — index FIRST with `bcftools index -t`, then count. A build script
that counts before indexing aborts mid-way with "Could not retrieve index
file" even though both stage products are good; resume by indexing and
concatenating by hand rather than re-running the 20-minute pipeline.

### Self-built resources when public ones are missing

- germline_resource with real AF: N≥10 same-strain normals → HaplotypeCaller
  `-ERC GVCF` → GenomicsDBImport + GenotypeGVCFs → `bcftools +fill-tags
  -t AC,AN,AF` → strip FORMAT.
- PON: per-normal tumor-only Mutect2 (`--max-mnp-distance 0`) →
  GenomicsDBImport → `CreateSomaticPanelOfNormals`.

## Consumer-level acceptance (before registering in config)

1. Header/INFO sanity: required field present in DATA rows, not just declared.
2. Index region query: `bcftools view -H -r <contig>:<range>` returns rows.
3. Real consumer tool: `gatk IndexFeatureFile` (validates contig dictionary)
   or the consuming rule's stub run — contig-naming and INFO mismatches pass
   `ls -la` and die at job start.
4. Backfill the workflow config key AND the resource-dir README in the same
   change; grep the repo for the old path when relocating a resource.
5. For DERIVED resources, also verify the DERIVATION actually filtered: run a
   composition probe on the product (`bcftools query -f '[%GT]\n' | sort |
   uniq -c | head`) and compare against the expected mix. A filter that
   silently no-ops passes every format check — record count equal to the
   SOURCE count (e.g. 83M product from an 83M source) or a 96% `0/0` share
   in a "carried-variants-only" resource is the tell. Gate on expected-count
   arithmetic (source polymorphic × expected carried fraction) before
   trusting the build.

## bcftools filter-expression pitfalls (silent, not fatal)

- After `view -s <sample>` subsetting, use the INDEXED genotype form
  `GT[0]="alt"` to keep sites that sample carries. The bare `GT="alt"` form
  (no sample index) silently NO-OPS in several bcftools builds (seen on
  1.13): view emits EVERY row, the filter applies to nothing, and nothing
  errors — the failure mode is a resource 13× too big, discovered only by
  the composition probe above.
- Any `-i`/`-e` expression containing quotes, brackets, or spaces MUST be
  `shlex.quote()`d before joining into the generated shell command — a bare
  `" ".join(cmd)` lets bash eat the quotes (`GT="alt"` → env-var assignment
  + `&&` as a shell operator) and the tool exits printing its usage text
  into the rule log. Probe a new expression on a `head`-bounded slice of the
  real file FIRST, checking row counts on both sides, before wiring it into
  a rule that will run for 20 minutes per attempt.
- `bcftools annotate -x FORMAT` removes the FORMAT **header definitions**
  but a post-subset single-sample GT data column can survive as a `GT\t0/0`
  tail — verify the product's column count (`awk -F'\t' '{print NF}'` == 8
  for sites-only) rather than trusting the flag name.

