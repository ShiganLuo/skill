# Command joining in run block scripts — `shlex.join` vs `shlex.quote`

## Execution surfaces (verified empirically, snakemake 9.22 + apptainer)

| code | interpreter |
|---|---|
| `run:` block Python (receipt writing, etc.) | the **snakemake process interpreter** (smk env Python) — never the rule's conda env/container, even when the rule carries `container:` |
| `shell()` commands and `bin/*.py` engines they launch | **inside** the rule's conda env / apptainer container |

Probe evidence: a rule with `container: <sif>` shows `sys.executable` = smk env
`python3.12` in the run block while `shell("which python")` resolves the sif's
`/opt/conda/envs/<env>/bin/python`. Do not attribute run-block behavior to the
module env's Python version.

## `shlex.join()` is forbidden (both surfaces)

`shlex.join()` requires Python 3.8+ (`AttributeError: module 'shlex' has no
attribute 'join'` below that). Where the version risk actually lives:

- **Container surface (engines / shell-side python) is the real risk**: module
  envs pin loose floors — scTE `python>=3.6`, mimseq `python>=3.7` — that may
  resolve to <3.8. `star_3pass/bin/gene_specific_align.py` calls `shlex.join`
  in 10+ places and survives only because `star.yaml` pins `python=3.11`;
  loosening that pin breaks it at runtime.
- **Run-block surface** inherits the snakemake process version (smk env =
  3.12 today, but a .smk must stay portable to whatever interpreter runs
  snakemake). The safe forms cost nothing and cover both surfaces uniformly.

## Two safe alternatives (both Python 3.3+)

```python
# Option A: plain join — safe args only
f.write(" ".join(cmd) + "\n")

# Option B: shlex.quote each arg — handles spaces and shell metacharacters
f.write(" ".join(shlex.quote(str(x)) for x in cmd) + "\n")
```

## Decision rule

| Scenario | Use |
|---|---|
| All args are hardcoded strings, flags, numbers, standard paths | `" ".join(cmd)` |
| Any arg is dynamic, user-provided, or may contain spaces/metas | `" ".join(shlex.quote(str(x)) for x in cmd)` |

## Why not always use shlex.quote?

`shlex.quote` wraps every arg in single quotes, which makes the generated script less readable
for debugging. When all args are safe (tool paths, flags, numbers), plain join is cleaner.

## Import

`import shlex` is already in `common.smk`; no extra import needed in modules that include it.
Engine scripts (`bin/*.py`) need their own `import shlex` (self-contained rule).

## Related pitfall

Section 7b in SKILL.md covers a different issue: multi-word parameter values (e.g. Java JVM options)
that need shell-level quoting inside the cmd list. That uses `f'"{value}"'` wrapping, not `shlex.quote`.
Use `shlex.quote` when the concern is argument-level safety, not shell-level value grouping.
