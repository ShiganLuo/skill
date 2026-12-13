# Concurrent Script File Collision in Shared Directories

## The Bug

When multiple wildcard combinations share the same `sample_outdir`, concurrent Snakemake jobs overwrite each other's scripts if timestamps match.

## Real Case: star_index

`star_index` rule uses `os.path.dirname(output.index_file)` where output is `directory(outdir + "/index/{genome}")`:

```python
sample_outdir = os.path.dirname(str(output.index_file))
# GRCm39: dirname(".../index/GRCm39") = ".../index/"
# GRCh38: dirname(".../index/GRCh38") = ".../index/"
# SAME directory!

script = os.path.join(sample_outdir, f"star_index_{current_time}.sh")
# Both write to .../index/star_index_20260911_171441.sh
```

GRCm39 writes first, GRCh38 overwrites it. GRCh38 then runs the GRCm39 script (wrong genome), fails with confusing STAR errors about tmp directories.

**Symptom**: `could not make temporary directory: .../tmp_star_GRCm39/` when building GRCh38 index. The log shows GRCh38 input/output paths but the script contains GRCm39 commands.

## Fix

Include wildcard values in the script filename:

```python
# WRONG
script = os.path.join(sample_outdir, f"star_index_{current_time}.sh")

# RIGHT
script = os.path.join(sample_outdir, f"star_index_{wildcards.genome}_{current_time}.sh")
```

## Shared --outTmpDir Collision (star_align multi-instance)

STAR 2.7.x `--outTmpDir` semantics (verified by probe): STAR creates ONLY the
leaf directory. It dies `could not make temporary directory` both when the
leaf already exists AND when its parent dirs are missing. A tmp path like
`/tmp/star_align/{genome}/{sample_id}` therefore breaks twice over when a
subworkflow instantiates the same `star_align` rule several times per sample
(RNAseq/DR: TEtranscripts/featureCounts/SNP/fusion): the parents are never
created, and even with parents present the concurrent instances share one
dir and EEXIST-kill each other (plus their `shutil.rmtree` wrappers rip a
sibling's live tmp dir).

Fix: name the tmp dir uniquely per job instance — flatten the absolute
outdir+genome+sample path under `tmp_dir_root()` (`common.smk` `job_tmp_dir()`)
— and in the run block `shutil.rmtree` the leaf + `os.makedirs` its parent
immediately before invoking STAR. The same run block's timestamped receipt
carries only the module rule name (`star_align_<sample>_<ts>.sh`), so
same-second instances also collide in the flat RECEIPT_DIR and can
wiring `shutil.copyfile(script, plain_script)` — add the branch token
(basename of the module outdir) to the receipt filename too. The `log:` /
`benchmark:` paths keyed only on wildcards collide the same way (four
instances writing one `star_align.log` / `star_align.benchmark.tsv`);
disambiguate with a PATH SEGMENT (keep the basename), because
`calibrate_resources.py` attributes benchmark rows by basename stem
(`resolve_rule`) and swaps log→benchmark suffixes per job — renaming the
file breaks attribution, a new parent dir does not.

## Rule

If `sample_outdir` is derived from `os.path.dirname(output)` on a `directory()` output, it may be a shared parent directory. Always include relevant wildcards in the script filename to prevent collisions.

Safe: `sample_outdir = str(output.some_dir)` — per-wildcard output directory.
Dangerous: `sample_outdir = os.path.dirname(str(output.some_dir))` — shared parent.

## Verification

```bash
grep -rn 'f".*_{current_time}\.sh"' modules/
```

Check each hit: is `sample_outdir` truly per-instance, or a shared parent?
