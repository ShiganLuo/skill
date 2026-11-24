---
name: omics-smk-spec-first
description: Use before writing Omics .smk. Load spec checklist first.
---

# Rule

Before writing or editing ANY `.smk` file in `workflow/Omics/modules/`, load the spec checklist and follow every item:

```
skill_view(name='omics-script-engineering', file_path='references/module-spec-compliance-checklist.md')
```

Also read `modules/modules.md` for the authoritative spec (the checklist is a distillation, not a replacement). Then pick a reference module with the same shape (per-sample = `msi.smk`, cross-sample = `trgt.smk`) and mirror its structure.

# Why

Writing a non-conformant .smk and fixing it after the user complains is a recurring failure. The checklist covers the mandatory rules that are commonly missed:

- Naming coupling (yaml filename + `name:` + `config["env"]` + `config["Params"]` all = module dir name)
- Global area: only config 一等字段 / 指令派生名 / input 函数 — no helper functions, no if/else, no abbreviations (`SAMPLES`→`samples`, `PROC`→`Procedure`)
- run: block template (`open(log_path, "w")`, `setup_logger`, `rule_logger.info` start/Executing, `rule_logger.error` + `raise RuntimeError`)
- `" ".join(shlex.quote(str(x)) for x in cmd)` — NEVER `shlex.join()` (Python < 3.8 conda envs)
- `plain_script` = `f"<rule>_{wildcards.sample_id}.sh"` (per-sample rules)
- `echo "<tool> <action> for {sample} was completed successfully"`
- Thread exports (`OMP_NUM_THREADS={threads}` etc.) for rules with `threads:`
- Optional files: unpack input function (pattern 1) or `[x] if x else []` (pattern 2) — NEVER return `None`
- Every module MUST have `rule <name>_result:` aggregation rule

# Verification (before finishing)

```bash
snakemake -s modules/<Name>/<Name>.smk --configfile <config>.json --list-rules
```

Must list all rules including `<name>_result`, with no `sif()` warnings.
