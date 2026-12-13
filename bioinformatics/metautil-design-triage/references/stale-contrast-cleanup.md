# Stale contrast cleanup (results vs current design)

Use when the meta design/pairing changed and an existing results tree still
holds contrasts from the old scheme (clean out pairing results that are not
in the current pairing scheme, plus everything derived from them).

## Procedure

1. Establish the CURRENT scheme first: probe
   `MetadataUtils(outdir=<scratch>, meta=<meta>).run()` and print
   sample_pairs/group_pairs (see SKILL.md pitfalls before trusting empty
   output). Never infer the scheme from the old `raw.json`.
2. Enumerate existing pairing-derived outputs:
   - `find <outdir> -name '*_vs_*' -not -path '*/log/*' -not -path '*/.snakemake/*'`
     — the contrast dirs;
   - `raw.json` → `Params/DESeq2/group_pairs` — what the last run actually
     used (may be an all-pairs group-column fallback rather than design
     contrasts).
3. Classify every hit before deleting.
   DELETE with the pairs (contrast-derived):
   - `diff_expression/<genome>/<contrast>/` (incl. TEcount/TElocal DESeq2
     outputs);
   - `function/<genome>/<contrast>/` (GO/KEGG/GSEA of that contrast's DEGs);
   - aggregate figures that enumerate contrasts (e.g.
     `de_updown_per_contrast.png`, `de_summary.png`) and their
     `manifest.tsv`;
   - report artifacts whose generating `.sh` lists `--contrast` args — read
     the script to find every dependent; the report embeds those contrasts.
   KEEP (not contrast-derived):
   - `counts/`, `transcripts/` (incl. TE chimeric group summaries),
     `fusion/`, `QC/`, `function/<genome>/gsva/` (expression-matrix level);
   - per-sample DNA dirs (germline / cnv / burden);
   - non-DE aggregate figures (burden overview, chimeric ratio);
   - `log/`, `raw.json`, resource history TSVs (run records).
4. Check whether `results/<genome>/<x>` entries are SYMLINKS into the
   analysis dirs first — then there are no separate report copies to clean;
   deleting the real dirs covers them.
5. Write a removal manifest (`du -sh` + `find -type f` per target) to
   `<run_root>/cleanup_<YYYYmmdd>_removed_manifest.txt`, then `rm -rf` an
   explicit path list (no globs), then verify: no `*_vs_` paths remain and
   every keep-set item is intact.

## Pitfalls

- Treat `--contrast`-driven report artifacts (pptx/xlsx + their figure
  manifest) as downstream and delete them in the same pass — keeping a
  compiled record of contrasts the user just invalidated is exactly the
  stale content the cleanup exists to remove.
- Rules whose outputs were deleted re-run on the next snakemake invocation;
  if their contrast inputs are gone too, the DAG fails on missing inputs.
  That is the expected state after a design change — report it, don't
  fabricate placeholder inputs during cleanup.
