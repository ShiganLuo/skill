# Provisioning a new repo env SIF (`/data/16T/Database/env/<name>/`)

Before provisioning anything, REUSE an existing SIF: the config `env` map is
keyed per module, so several modules may point at ONE image. Known shared
toolchain: `/data/16T/Database/env/function/function.sif` serves the python
scientific stack (numpy, pandas, scipy, matplotlib) and NOT sklearn — a
module that needs sklearn must drop the dep or get its own env. The module's
own yaml still declares its true deps even when the config maps it to a
shared SIF. Only when no image covers the toolchain: every distinct module
env yaml becomes a SIF the user builds once and registers. On this host the
env dir carries a triple:

```
/data/16T/Database/env/<name>/<name>.yaml   # conda spec (kept beside the module's copy)
/data/16T/Database/env/<name>/<name>.def    # apptainer definition
/data/16T/Database/env/<name>/<name>.sif    # built image
```

1. Write `<name>.yaml` (channels conda-forge + bioconda; pin the tools that
   drive results). Keep it identical to the module-side yaml — the module's
   `conda:` directive and the SIF must describe the same env.
2. Copy an existing def in the env dir (the micromamba-bootstrap ones are the
   current pattern) and rename every env reference to `<name>`. Build in the
   env dir: `apptainer build <name>.sif <name>.def` — unprivileged build
   works on this host. Registry mirrors in the def's `From:` line time out
   transiently; a plain retry succeeds, only switch the mirror when a retry
   still fails (and some mirrors 403 individual images — a mirror that works
   for one base image may not carry another). In `%post`, every command goes
   on its OWN line under `set -e` — an `a && b && c` chain swallows a failing
   `a`, so `micromamba env create` can fail while the build still reports
   success with a completely EMPTY env (the later verify step is what catches
   this; the def should fail loudly on its own). **EVERY command that could
   ever prompt gets `< /dev/null`** — the %post body is delivered to bash
   THROUGH STDIN (the `bash << 'ENDOFSCRIPT'` wrapper literally makes the
   script the stdin stream), so an interactive probe like micromamba's
   `Confirm changes: [Y/n]` CONSUMES THE REST OF THE SCRIPT as its answers:
   all later commands silently vanish and the build still reports success
   (observed: a post-create shim block never ran, three builds deep). Probe
   any new prompt-capable command the same way. The auto-generated defs
   already carry `micromamba env create ... && micromamba clean && rm ...` as
   ONE line — split it into three when copying a def, never propagate the
   chain (and add `< /dev/null` — the split makes later lines vulnerable to
   the stdin theft that the one-liner accidentally survived). The
   generator (EnvUtil.py) still EMITS the chain, so a regenerated
   def silently restores the bug — fix the generator template when you meet
   it, and re-check any def a tool rewrote. On a rebuild over a working SIF,
   rename it to `<name>.sif.bak-<base>` first and keep it until the new image
   passes verification.
3. Verify the IMAGE, not the yaml: `apptainer exec <name>.sif <tool>
   --version` for every tool the rules call. PATH comes from the def's
   `%environment` block — if it was omitted the tool is "not found" inside
   the container only, while the yaml looks fine.
4. Register `"<name>": "/data/16T/Database/env/<name>/<name>.sif"` in the
   workflow config `env` map (see the `sif()` resolution rules in SKILL.md
   step 2 — the fallback keys off the module dir basename and breaks for
   standalone runs). Then export an explicit spec beside the triple
   (`apptainer exec <name>.sif micromamba env export -n <env> --explicit >
   `<name>.spec.txt`) so a rebuild can install with ZERO solving.

## Renaming a copy-pasted env yaml (name: relic)

On a module audit, check `<module>.yaml`'s `name:` field equals the module
 directory name — a `name:` inherited from the module the yaml was copied
 from (`name: star` inside `spectrum.yaml`) still RESOLVES at runtime
because `sif()` keys on the yaml FILENAME stem and never reads the yaml
content, so nothing fails until someone rebuilds. Renaming `name:` breaks
NOTHING at runtime either: keep the workflow config `env` map pointing at
the existing (foreign-named) SIF, sync the module-side def/dockerfile to
the new name with a header note naming the delivered SIF's actual
filename, mirror the rename in the env-dir triple when one exists, and
flag the SIF rebuild as separate env work — never rebuild a working image
mid-task just to make names pretty.

## Slow builds are usually solving, not downloading

A stalled env create at ~100% single-core CPU is the SAT solver, not a hung
download — big specs mixing perl stacks (ensembl-vep), RepeatMasker and
R/bioconductor can solve for tens of minutes. Tell the phases apart from
micromamba's own progress lines (repodata fetch → "Resolving Environment" →
download/extract) and the CPU profile. A stall in the NETWORK phase (repodata fetch or
package download, CPU idle) is a different animal: the campus gateway
drops the post-quantum TLS key share newer OpenSSL sends, so in-build
conda/libmamba/Python downloads hang while host `curl` reaches the same
URLs — export `OPENSSL_CONF` pointing at a Groups-restricted OpenSSL cnf
for the whole build (`%files` the cnf into the image and `export
OPENSSL_CONF=<cnf>` at the top of `%post`; recipe and cnf:
`Omics/docs/server_no_internet_troubleshooting.md` §8, precedent def:
`Database/env/minimap2/minimap2.def`). curl/Go-based pulls are unaffected.
Mitigations, cheapest first:

- Rebuild from the step-4 explicit spec — no solving at all.
- Drop the `defaults` channel from yamls (conda-forge + bioconda is the
  bioconda-supported pair); defaults adds flat-repodata fallbacks and
  cross-channel backtracking.
- Pin the heavy packages (each free version choice is a backtrack source);
  for still-slow specs build in layers: create with the core packages, then
  one `micromamba install` per heavy group inside `%post`.
- A wrong package name only fails AFTER the in-container solve — run the
  yaml-audit name checks above before starting any build.

## Auditing an existing env yaml for missing packages

When asked whether an env yaml lacks packages (or before trusting a stale
one), inventory the code it must run, then verify with the solver:

1. **Inventory three sources** across the module's whole `bin/` tree:
   third-party imports (`grep -E '^\s*(import |from )'`), every external
   command string in run blocks / `_run_cmd` lists, and R `library()` calls.
   Map each to its conda package — module names differ from package names
   (`vcf` → pyvcf, `yaml` → pyyaml; R: CRAN packages are `r-*`, Bioconductor
   packages `bioconductor-*` — a `bioconductor-*` name for a CRAN package
   does not exist and is a common wrong guess that fails env create).
2. **Name-check** every candidate: `mamba repoquery search -c conda-forge -c
   bioconda <pkg>`. Always pass the SAME `-c` flags the yaml declares — a
   bare `mamba create` uses the host condarc and reports "does not exist"
   for packages the yaml's channels carry.
3. **Co-installability with split dry-run solves** — one `mamba create
   --dry-run -n probe -c conda-forge -c bioconda <stack...>` per stack
   (python / bio tools / R). A monolithic solve of a huge spec
   (ensembl-vep / repeatmasker class) crawls for tens of minutes; split
   stacks surface the same incompatibilities in seconds-to-minutes, and the
   SIF build is the final full solve anyway.
4. A wrong package name combined with a chained `%post` is the quiet
   empty-SIF path (step 2) — fix the name FIRST, rebuild, then run the
   per-tool image probes.

## When a tool is missing inside the SIF: inventory, then consider the official image

"Executable file not found in $PATH" inside a built SIF has two distinct
causes with different fixes — diagnose before rebuilding:

- **PATH problem**: the binary exists in the image but `%environment` does
  not put its dir on PATH (the def's activate.d/profile.d file never ran
  under `apptainer exec`). Fix the def's `%environment` block.
- **Incomplete image**: the package genuinely does not ship the entrypoint.
  Some bioconda packages are wrapper-only shells: inventory what the image
  really contains before trusting the recipe — `apptainer exec <sif> bash -c
  'ls /opt/conda/envs/<env>/bin'`, read the installed tool's conda-meta JSON
  (`/opt/conda/envs/<env>/conda-meta/<pkg>-*.json`, its `files` list), or
  extract the upstream `.conda` file (`unzip` → zstd -d → tar -tf) and count
  its files. Wrappers referencing a `BINARYSUB`-style directory that does not
  exist mean the binaries and models were never in the package — NO def fix
  recovers them.

**When the vendor ships an official docker image, rebuild from it.**
`Bootstrap: docker` / `From: <mirror>/vendor/image:tag` replaces conda-layer
fixes entirely: entrypoints, binaries, and bundled models all arrive
consistent, and the repo's CLI contract is normally unchanged (verify the
module .smk invocation against the official `--help`, then smoke-test
end-to-end — a tiny synthetic reference + reads through the real entrypoint
beats `--help` alone). Keep the reason for the rebuild in the def's header
comment (what was broken, what the new base is) so the next session does not
re-derive it, and keep the old image as `<name>.sif.bak-<oldbase>` until the
new one is verified.

Registry reachability check first: `docker.m.daocloud.io` serves 401 on
`/v2/` even when it works (auth-wall on the ping), so test with an actual
manifest request or a short `apptainer pull` to a dir with ten-plus GB free
(`--disable-cache` still needs ~2x the image size for the OCI→SIF
conversion).

## Tool <-> database version pairing

Reference DATABASES carry a format version tied to specific tool versions
(e.g. FamDB h5: format 2.0 read by RepeatMasker <=4.2.3's bundled famdb.py,
format 3.0 by RM 4.2.4 + the famdb 3.0.0 conda package). A mismatch fails
deep inside the reader with a format-version complaint, not at a friendly
checklist. When they disagree, prefer PINNING/SWAPPING the env tool version
to the database format you already have over re-downloading a multi-GB
database — a 10-minute env rebuild beats a multi-hour, tens-of-GB download.
The reverse (fetch the DB matching your pinned tool) is right only when the
database is small or separately needed. Partitioned databases (Dfam FamDB
splits by taxonomy) need the root partition plus the partition holding the
target species — read the release's README.txt partition table before
downloading; never fetch the whole collection speculatively. Check what the
conda package already ships inside the image's own library dir first (some
RepeatMasker builds bundle the root partition) — only fetch the missing
partitions.

A curated species library extracted from FamDB (`famdb.py -i dfam.h5
curate`) is a small FASTA that BYPASSES species lookup entirely when passed
as RepeatMasker `-lib` — build one when the container's Dfam lacks the
species partition, store it with the FamDB data under
`Database/Reference/famdb/` (NOT under `Database/env/` — env dirs get
rebuilt/wiped), and wire its path as the module's `te_lib` config key with
the node.py fallback pointing at the Reference location. When a
`Could not find user specified library` error appears, `find
/data/16T/Database -name '<basename>'` first — the file usually MOVED, and
both the fallback and any live raw.json must be repointed in the same edit.

## Large reference databases

Multi-GB downloads from international hosts run at a few hundred KB/s
single-stream. Use `scripts/parallel_download.py <url> <out> [threads]`
(byte-range chunks into a preallocated file, ~10-20x faster, per-chunk
retries) and chain further steps on its final `done:` line. Database files
belong under `/data/16T/Database/env/<db>/` (or the matching reference dir)
as permanent resources; download logs, partials, and wrapper scripts are
debris — remove them once the data is verified. After decompressing, verify
the data with the TOOL's own reader on a tiny probe (not just file size):
a truncated or mid-gunzip artifact surfaces as a corrupt-file error that
looks like a version problem.
