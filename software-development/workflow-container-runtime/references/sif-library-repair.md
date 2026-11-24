# Repairing a SIF with missing/mismatched shared libraries

For conda-based images whose internal solve was inconsistent: the tool's
binaries link a soname (e.g. `libboost_filesystem.so.1.85.0`) that the
image does not ship (it carries 1.91.0 instead). The container STARTS
fine; every C++ binary dies at load with `error while loading shared
libraries`, exit 127. Typical trigger: the tool's conda package declares
an unpinned dependency (bioconda manta depends on bare `libboost`), so
the image was born broken at build time — no rerun, bind, or PATH fix
helps, and no previous working run ever existed to diff against.

SIF <-> sandbox conversion runs no `%post`, so the whole repair needs no
root and no fakeroot — unlike rebuilding from a def file.

## 1. Diagnose in-container

```bash
apptainer exec <sif> sh -c '
  ldd /opt/conda/envs/<env>/libexec/<binary> | grep "not found"  # missing sonames
  find /opt/conda -name "lib<libname>*"                          # version actually shipped
  ls /opt/conda/envs/<env>/conda-meta/ | grep -iE "<libname>|<tool>"  # what the solve recorded
'
```

The mismatch between the recorded package version and the requested
soname is the proof; quote it in the triage report.

## 2. Repair (rootless)

```bash
work=/scratch/sif-repair && mkdir -p "$work" && cd "$work"

# extract to a writable sandbox (unprivileged)
apptainer build --sandbox sbx <broken.sif>

# fetch ONLY the missing library, at the exact version ldd asked for
mamba create -p ./libfix --override-channels -c conda-forge \
    <libpkg>=<X.Y.Z> -y

# copy the missing sonames into the env's lib dir
cp libfix/lib/<lib>_<name>.so.<X.Y.Z>  sbx/opt/conda/envs/<env>/lib/

# scope check: ldd-scan EVERY binary the tool ships — the runtime failure
# names one soname at a time; the scan names all of them (and any second
# missing library) in one pass
apptainer exec sbx sh -c '
  for b in /opt/conda/envs/<env>/libexec/*; do
    ldd "$b" 2>/dev/null | grep -c "not found"; done | sort | uniq -c'
# every count must be 0; then prove execution, not just linkage:
apptainer exec sbx /opt/conda/envs/<env>/libexec/<binary> --help

# repack (unprivileged)
apptainer build <fixed.sif> sbx
```

## 3. Deploy and pin

- Back up the original sif before overwriting it in the env dir.
- Pin the library in the source yaml (`libboost=1.85.0`) so the next
  rebuild does not silently regress — the repair fixes this image, the
  pin fixes the recipe.
- Validate through the FULL generated wrapper of the failing rule, not
  just the binary that errored: multi-stage tools often have a pure-Python
  config stage that passed all along (configManta.py) and a C++ stage that
  never ran (runWorkflow.py) — the fix is only proven when the last stage
  completes on a small real-data fixture.
