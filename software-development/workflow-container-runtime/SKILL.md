---
name: workflow-container-runtime
description: Use when Snakemake --sdm apptainer must work on a host.
version: 1.1.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [apptainer, singularity, snakemake, containers, linux, hpc]
    related_skills: [omics-script-engineering, debugging]
---

# Workflow Container Runtime

Provision and troubleshoot the host runtime behind Snakemake's `--sdm
apptainer` integration: an `apptainer` (or `singularity`) binary that is on
PATH for the environment running snakemake AND able to actually start a
container. Applies to any Linux host (multi-server HPC-style setups
included).

## When to Use

- Snakemake `--sdm apptainer` runs fail at DAG build or job start with
  missing-command, setgroups, or user-namespace-mapping errors.
- Provisioning a new Linux server to run container-backed Snakemake
  pipelines.
- Deciding between conda/pip/deb apptainer installs, setuid vs non-suid.
- Data visibility inside containers for repo runs: deciding whether a path
  needs a manual `--bind`, or making a tool find reference data at an
  internal container path.

## Data visibility in repo-integrated runs

The Omics repo runner (`run.py`) collects bind paths itself: it walks the
workflow config JSON, treats every string containing `/` as a path, and
binds each parent directory (collapsed) into every job's container. Any
data reachable through a config entry is therefore visible automatically —
NEVER add a manual `--bind` for config-referenced data; a config path that
is not visible means the path itself is wrong (foreign server, typo), and
the fix is the config value. Manual `--bind` is only for ad-hoc
reproductions of a rule's command outside the runner (see the auto-bind
pitfall below).

## Host vs container filesystem in rule code

Snakemake executes a rule's `run:` block on the HOST; only `shell()` calls
are wrapped in the container. Consequences: `os.path.exists` on a container
path (e.g. `/opt/conda/envs/...`) is always False and raises misleading
FileNotFoundError, and `os.symlink`/writes into a SIF-mounted path are
impossible (read-only image). Design rule: probe container paths via a
`shell(..., read=True)` check, perform any in-container file placement via
shell lines in the generated wrapper script, and degrade gracefully (warn
and continue) when a host-side check is impossible — never raise from a
host-side check of a container path.

To make a container tool find data at its internal lookup dir (e.g.
RepeatMasker's `share/RepeatMasker/Libraries/famdb`), either:
1. bake `ln -sf <host path> <internal dir>/` entries into the image at
   `%post` (symlink targets need not exist at build time; they resolve at
   runtime through the automatic binds — the SIF stays small and the data
   stays single-copy), or
2. bind-mount a host dir over the internal dir — apptainer auto-creates
   missing mountpoints, so the target dir need not exist in the image.

## SIF selection for a module: reuse before build

The module's `<module_dir>.yaml` is the single source of dependency truth; the
SIF is either its build artifact or a verified equivalent image. Decision
order:

1. **Reuse an existing image** (pure-Python script modules) when a probe
   proves it covers EVERY yaml dependency. Alias it explicitly in the env
   map (`"<yaml-stem>": "<env_dir>/<owner>/<owner>.sif"` — precedent:
   sexcheck -> fragment_size.sif, qc_summary -> report.sif). Explicit mapping
   only; the filesystem fallback is never a reuse mechanism (exit-255
   pitfall below).
2. **Build a dedicated image** when the module ships a binary toolchain, the
   yaml pins versions that must hold for reproducibility, or no image covers
   the deps. Keep the `.def` generated from the yaml; `apptainer build`
   output goes STRAIGHT to the path `sif()` resolves
   (`<env_dir>/<module_dir>/<module_dir>.sif`) — a scratch build proves
   nothing about the deployed file.

Probe before aliasing, and again after building or after any shared image is
rebuilt (`scripts/probe_sif_coverage.sh` scans a whole image dir in one run):

```bash
scripts/probe_sif_coverage.sh "numpy scipy pandas matplotlib" <env_dir>/*/*.sif
apptainer exec --bind <data roots> <candidate.sif> \
    python modules/<tool>/bin/<script>.py --help
```

An image missing one dependency still "works" until a real job imports it —
the failure lands at job runtime. A reused image is governed by its OWN
module's yaml and drifts across rebuilds (pandas 2 -> 3 class): re-probe every
alias pointing at a rebuilt image, never alias away a module whose yaml pins
must hold, and report the VERSION tuple when recommending reuse — import
coverage is not version equivalence.

Registration goes in BOTH the workflow template's env map and the
already-materialized run config (failure shape: exit-255 pitfall below).
When container conventions are missing from the repo, land them in
modules.md (SIF 镜像选用 section) in the same change — principles belong
in-repo, not only in the reply. And apply the convention RETROACTIVELY in
that same turn: repoint the existing env entries to the shared image,
delete the superseded dedicated image, and fix every doc example that
names it — documenting a reuse principle while leaving the motivating
redundant artifact in place is only half the job and reads as unfinished.

## Procedure

1. **Check visibility first.** `which apptainer singularity` in the exact
   environment that runs snakemake (the launcher's env, not necessarily the
   interactive shell). Snakemake's build-time error `The apptainer or
   singularity command has to be available in order to use apptainer/singularity
   integration.` means only that: the binary is not on that interpreter's
   PATH.
2. **Check it can START a container**, not just print a version:
   `apptainer exec <any.sif> true`. `apptainer --version` succeeding proves
   nothing.
3. **If start fails on user-namespace errors, probe the host:**
   ```bash
   sysctl kernel.unprivileged_userns_clone kernel.apparmor_restrict_unprivileged_userns
   unshare --user --map-root-user true
   ```
   If `unshare` is denied, the host blocks unprivileged user namespaces and a
   non-suid apptainer can never work here — go to step 4.
4. **Install the setuid build** (preferred fix). Download
   `apptainer_<v>_amd64.deb` and `apptainer-suid_<v>_amd64.deb` from the
   apptainer GitHub releases (never the `trixie+`-suffixed builds — those are
   for Debian trixie), then:
   ```bash
   sudo apt install fakeroot uidmap
   sudo apt install ./apptainer_<v>_amd64.deb ./apptainer-suid_<v>_amd64.deb
   ```
   Both debs in ONE command. Verify:
   `ls -l /usr/libexec/apptainer/bin/starter-suid` shows `-rwsr-xr-x`.
5. **De-shadow the binary.** If a conda env also carries apptainer, its copy
   wins on PATH while the env is active — remove it
   (`conda remove -n <env> apptainer`) or reorder PATH, then confirm
   `which apptainer` resolves to the system install.

When a setuid install is impossible, alternatives are:
`kernel.apparmor_restrict_unprivileged_userns=0` (persist under
`/etc/sysctl.d/`), or an AppArmor profile for apptainer containing `userns,`.

## Pitfalls

- `apptainer-suid` depends on the matching `apptainer` package: installing
  the suid deb alone leaves it unconfigured (dpkg reports the dependency
  error; `dpkg -l` shows `iU`/`rc`). Both debs go into one `apt install`.
- The suid deb's only payload is the setuid `starter-suid`; without it the
  tool silently falls back to non-privileged mode and re-raises the same
  failure. On hosts blocking unprivileged userns the suid package IS the fix,
  not an optional extra.
- Non-suid (e.g. conda-installed) apptainer fails on Ubuntu 24.04 at container
  start with `Could not write info to setgroups: Permission denied` and
  `Error while waiting event for user namespace mappings: no event received`
  — the distro defaults `kernel.apparmor_restrict_unprivileged_userns=1`.
- Apptainer auto-binds only the CWD, $HOME, and the conf's `bind path`
  entries for AD-HOC container invocations — a data mount like /data/16T is
  NOT visible unless passed via `--bind`. The tool then reports the existing
  file as missing (e.g. "specify a valid RAW file location"). When
  reproducing a containerized command outside the repo runner, add `--bind`
  for every data root and confirm with `test -e <file>` INSIDE the container
  before believing any file-not-found error. (In-repo runs are different:
  the runner auto-binds config paths — see above.)
- `%post` runs in the build sandbox with NO host binds: a glob over a host
  path does not expand and produces a literal `*`-named symlink instead of
  an error. Create baked links with explicit filenames (a `ln -sf` to a
  not-yet-visible host path is fine).
- A wrapper script executed as `bash <path>` inside the container must live
  in a container-visible directory. Snakemake's `tempfile`/job scratch honors
  TMPDIR — a custom TMPDIR outside the binds makes every rule die with
  "No such file or directory" on its own generated script (the repo's runs
  bind `tmp:/tmp`, so default /tmp is safe). Same root cause as the
  tool-temp failures above: one TMPDIR fix at the runner covers both.
- A wrong-container labeling bug looks like a tool bug: when a generated
  wrapper's FIRST command belongs to tool A but the rule's `conda:`/
  `container:` point at tool B's env, the log ends with `<cmd>: command not
  found` inside a container that started fine. Read the generated wrapper
  script (not just the rule source) to see every binary it invokes, and
  pick the container that covers the union — or split the rule. A yaml
  listing a package does not mean the sif built from it carries the
  binary; verify with `apptainer exec <sif> which <cmd>` before rerunning.
- The complement — the binary EXISTS in the image but dies with `error
  while loading shared libraries: lib*.so.<ver>` (exit 127, container
  started fine) — is an internally inconsistent image: the conda solve
  inside it installed a different lib version than the binaries link,
  typically via an unpinned dependency (the source yaml looks innocent).
  Diagnose with `ldd <binary> | grep "not found"` in-container against the
  versions in `conda-meta/`; the repair needs no root — sandbox extract,
  copy exact-version sonames, repack: `references/sif-library-repair.md`.
  Pin the library version in the source yaml so a rebuild does not
  silently regress.
- The caller's TMPDIR leaks into every containerized job: a host-only
  TMPDIR (agent scratch dirs, custom shells) that is not bind-mounted makes
  in-container tools die at startup while creating temp files — GNU
  parallel (`Tmpdir ... does not exist`), Rust binaries (`Unable to make a
  temp file: ... PathError`), etc. The error names a path that exists on
   the host but not inside the container. Fix at the ROOT: set TMPDIR for
   the snakemake process itself to a bound tmp dir (e.g. in the runner's
   subprocess env, read from the config's tmp_dir) — snakemake mirrors its
   tmpdir resource (default: the launching shell's $TMPDIR) into
   TMPDIR/TEMP/TEMPDIR for every shell job, so one env fix covers all of
   them. Audit EVERY spawn path of the runner (a sanitizer on the
   single-command path does not cover a parallel multi-workflow launcher),
   and export TMPDIR in generated rule scripts that run temp-writing tools
   as a second layer for command replays that bypass the runner entirely.
   Do NOT retarget tmpdir via `--default-resources tmpdir=X`: specifying it
   activates the FULL default set (mem/disk sized from input size), silently
   changing scheduling — retarget the env instead. Verify the fix with a
   tiny real input slice, not `--help`: temp-file creation is lazy and
   `--help` never exercises it; GNU sort spills to TMPDIR only above its
   buffer, so force a spill with `sort -S 1M` when testing whether sort
   survives a given TMPDIR.
- An apptainer exit 255 wrapper-only log can ALSO mean the sif path
  resolved to a directory that does not exist: stem-keyed container maps
  (`config['env'][<yaml-stem>]`) fall back to `<env_dir>/<basedir>/
  <stem>.sif`, and when a module is included from a subworkflow the
  basedir is the SUBWORKFLOW dir. When adding a module that uses a yaml
  from a sibling module (`../samtools/samtools.yaml`), add an explicit
  `"<stem>": "<env_dir>/<module>/<stem>.sif"` entry to BOTH the workflow
  template's env map AND the already-materialized run config (it never
  refreshes from the template on a plain rerun) — the fallback path is only
  correct when the module is run standalone.
- `%post` conda/pip fetches use the IMAGE's Python/OpenSSL, not the host's:
  on networks whose gateway drops post-quantum ClientHellos the solve
  stalls at its first HTTPS fetch while host curl works fine (host and
  image bundle different OpenSSL majors). Export `OPENSSL_CONF` pointing
  at an OpenSSL config whose `[system_default_sect]` sets
  `Groups = X25519:P-256:P-384` before the conda commands in `%post`
  (ship the file via `%files`; the cnf text and full context live in
  `Omics/docs/server_no_internet_troubleshooting.md` §8) — harmless on
  healthy networks. Build as a normal user with `apptainer build
  --fakeroot` (needs /etc/subuid grants); the build output path rules
  below are unchanged.
- Repointing a rule family from a shared image to a new dedicated one
  touches THREE places in the same change: the rules' `conda:`/`container:`
  (`conda:` paths resolve relative to the rule file's directory — a yaml at
  the module root referenced from a `polygenomes/` subdir needs
  `../name.yaml`), the workflow TEMPLATE's env map, and the
  already-materialized run config (raw.json) — per-rule env-map entries are
  `sif()`'s TOP priority and silently override the new `container:` until
  all three are updated. A subsequent dry-run showing `software environment
  definition has changed` for those rules is the EXPECTED trigger, not a
  problem.
- A new module image built via EnvUtil with a `pip:` section whose import
  name differs case-wise from the package name dies at the POST-BUILD
  verification step (not during build): `_pip_to_import_name` lowercases
  the spec (`TElocal==1.1.1` -> `telocal`) and the in-container `import
  telocal` fails even though the wheel installed fine (`import
  TElocal_Toolkit` works). Fix in `_PIP_IMPORT_MAP`
  (e.g. `"telocal": "TElocal_Toolkit"`) — the SIF on disk is already good;
  rerun `apptainer all --force` (spec solve is cached) to confirm.
- Snakemake's `--sdm` (and `--rerun-triggers`) are MULTI-VALUE args: `--sdm apptainer <targets...>` swallows the first target and errors `invalid choice: '<target>'`. Always write the single-token form `--sdm=apptainer` / `--rerun-triggers=mtime` when targets follow. Likewise `--apptainer-args='-B /data -B /home/luosg'` must be one quoted token. Direct `snakemake --sdm=apptainer` outside the repo runner binds almost nothing (it passes `--home <workdir>`, hiding $HOME scratch dirs and /data), so ad-hoc rule reproductions need explicit `--apptainer-args` binds for the script, data and output roots even though run.py runs need none.
- A `fuse2fs not found, will not be able to mount EXT3 filesystems` INFO line
  is cosmetic and never blocks SIF execution — do not chase it.
- When this lands in repo docs: one recommended path, the upstream INSTALL
  link, and only outcome-changing gotchas (doc style rule lives in
  omics-script-engineering).