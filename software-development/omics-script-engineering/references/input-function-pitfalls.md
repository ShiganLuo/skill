# Input Function Pitfalls in Snakemake

## Trailing comma creates tuple, not string

Python trailing comma makes a 1-element tuple. Snakemake wraps tuples/lists as Namedlist.

```python
# WRONG — returns tuple ("path",), not string "path"
def get_input(wildcards):
    return f"{indir}/{wildcards.sample_id}/{wildcards.sample_id}.fq.gz",

# RIGHT — returns string
def get_input(wildcards):
    return f"{indir}/{wildcards.sample_id}/{wildcards.sample_id}.fq.gz"
```

Symptom: `" ".join(cmd)` fails with `TypeError: sequence item N: expected str instance, Namedlist found` at the element index where the input is used.

Root cause: Snakemake's `input.fastq` becomes a Namedlist wrapping the tuple. `Namedlist.__str__` may work for single-element lists, but `join()` sees the object type, not its string repr.

Fix: remove the trailing comma. Do NOT rely on `str(input.fastq)` as a workaround — it may produce `"['path']"` for multi-element Namedlists.

## Defensive str() cast for input objects

When using `input.X` in a `run:` block cmd list, cast to `str()` defensively:

```python
cmd = [params.tool, str(input.fastq), "-o", output.result]
```

This handles edge cases where Snakemake's input resolution produces a Namedlist instead of a plain string (e.g., single-element list from input function).

## Input function must return str or list, never tuple

```python
# WRONG — implicit tuple from trailing comma
def get_fq(wildcards):
    return f"sample.fq.gz",

# RIGHT — single string
def get_fq(wildcards):
    return f"sample.fq.gz"

# RIGHT — list for paired
def get_fq(wildcards):
    return [f"sample_1.fq.gz", f"sample_2.fq.gz"]
```

## Verify input function return types

Quick grep for trailing commas in return statements:
```bash
grep -n 'return.*\.fq\.gz",' modules/**/*.smk
grep -n 'return.*",' modules/**/*.smk | grep -v '#'
```

## `.get(key)` without default returns None — Snakemake rejects it

A rule's `input:` lambda that calls `dict.get(key)` with no default returns `None` when the key is absent. Snakemake wraps a single return value in a list, so the resulting input becomes `[None]` and the rule aborts with:

```
InputFunctionException in rule <rule_name>:
  Function did not return str or iterable of str. Encountered: [None] (<class 'list'>)
```

```python
# WRONG — None when the sample has no germline VCF
input:
    germline=lambda w: _s(w.sample_id).get("germline_vcf"),

# RIGHT — always give an empty-list / empty-string default for optional inputs
input:
    germline=lambda w: _s(w.sample_id).get("germline_vcf", []),
    splice=lambda w: _s(w.sample_id).get("splice_bed", []),
    strain=lambda w: _s(w.sample_id).get("strain_vcf", []),
```

Rule: every `input:` lambda that pulls from a config dict MUST pass an explicit default (`[]` for lists, `""` for strings). Snakemake accepts an empty iterable for optional inputs but chokes on `None`. Required inputs can use `["<key>"]` (bare key) to make the absence a config error instead of a `None` runtime error.

Symptom: `InputFunctionException` is raised at DAG-build time, before any job runs. The `Wildcards: sample_id=<X>` line in the error names the specific sample whose config was missing the key — check THAT sample's `samples` entry in the config JSON.
