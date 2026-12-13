# No Silent Fallback Convention

## Rule

Never write fallback code paths that silently change behavior when the expected state is missing. If a column, file, or configuration value doesn't exist, the code should **fail loudly** — not quietly fall back to a default or skip the step.

## Example

```python
# WRONG — silent fallback hides bugs
hvg_batch = "sample_id" if "sample_id" in adata.obs.columns else "sample"
hvg_batch = hvg_batch if hvg_batch in adata.obs.columns else None  # silently disables batching

# CORRECT — fail fast with clear error
sc.pp.highly_variable_genes(adata, batch_key="sample_id")  # KeyError if missing = good
```

## Why

Silent fallbacks mask data pipeline bugs. A missing column usually means upstream logic is wrong — falling back to `None` or a different column produces silently wrong results that are harder to debug than a crash.

User explicitly stated: "不要做fallback, fallback比报错还危险" (don't use fallback, fallback is more dangerous than an error).

## Exception

Fallback is acceptable when:
- The user explicitly asks for it
- It's a display-only choice (e.g., fallback from `sample_id` to `sample` column for a plot title)

Never use fallback for data processing logic.

## Selection tables and lookup misses

A lookup miss in a policy/selection table must be an EXPLICIT outcome (a
"not evaluable" verdict with a reason column), never a default verdict:
absorbing "row absent from the stats table" into a real verdict (reading
a missing GSEA row as "GSEA not significant") silently selects the wrong
downstream product, and the misclassification surfaces only when the user
audits a delivered figure. The two real miss causes are stale upstream
tables (built under another config's GMT/params and never regenerated)
and name mismatches — fix table provenance before trusting any selection
run that consulted it.

## Degradation is not fallback (error taxonomy for engines)

"Fail loudly" governs AUTHOR and CONFIG errors: bad CLI usage, missing
required config keys, schema violations, broken code — fail fast, always.
But a DATA-BOUNDARY condition (a gene set with zero usable members in the
ranked list, a requested set absent from the membership library, a
cosmetic layout overflow like a legend not fitting the canvas) is a
property of the data at hand, not a bug. Killing a multi-thousand-job run
over one degenerate unit is the "another error every day" failure mode the
user explicitly rejects. For those conditions: DEGRADE EXPLICITLY — a
warning in the rule log stating the condition and its count, plus a
structurally VALID placeholder product (zero ES curve, headered empty
table) so declared outputs exist and downstream jobs continue. Never
fabricate statistics in the placeholder, and never degrade silently
without the warning — that would be the fallback this file forbids. The
test: a config typo must crash immediately; a weird-but-parseable data row
must cost one warning line, not one failed job.

## Related Pitfalls

- aria2c download with `--continue=true` + server-side file corruption = infinite retry loop. The `spin_until_success` pattern retries the same bad data forever. When `gzip -t` fails on a file whose size matches HTTP `Content-Length`, the source is corrupted — retry won't help. Switch download source (NCBI SRA prefetch instead of ENA HTTP).
