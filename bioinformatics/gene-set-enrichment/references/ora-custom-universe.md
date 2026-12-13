# Ad-hoc ORA on selected gene sets (custom universe)

For enrichment on gene sets that did NOT come from the pseudobulk DEG
pipeline (peak-nearest genes, hotspot-proximal genes, region-associated
gene lists).

## Step 0: inventory the repo's enrichment tooling before writing anything

- `modules/enrichment/bin/go-kegg.py` — gseapy/Enrichr backend, ORA + bar
  charts; organism human/mouse only; uses Enrichr's DEFAULT background;
  `enrichment.smk` is a placeholder (no rules) — call the engine by import.
- `modules/function/sv_go_kegg` (+ `modules/function/bin/sv_go-kegg.r`) —
  clusterProfiler with org.Hs/Mm/Mmu.eg.db, macaque first-class
  (`-s macaque`, KEGG `mcc`); input is a VEP-annotated SV tab SYMBOL
  column; `enrichGO`/`enrichKEGG` pass NO universe (OrgDb-wide default).
- `modules/function/pseudobulk_go` — the DEG-pipeline enrichment (this
  skill's main body).

A standalone script is justified only when the statistical口径 needs a
custom background or an input none of them accepts — state that reason in
the deliverable README. Investigate these BEFORE writing code; the user
expects existing modules to be found first, not after.

## Custom-universe口径 (standing rule)

When the query set is a SELECTED subset (regions/peaks that passed a
statistical test), the universe must be the genes that were eligible for
selection (e.g. within the same distance window of ALL tested elements),
not the whole genome and not the annotation DB's full gene list.
Default-background tools (Enrichr, clusterProfiler without `universe`)
inflate significance for selections concentrated in annotation-rich
regions. The query set must be EXACTLY the set shown in the companion
figure; the figure's data TSV is the audit record.

## Offline GO annotation: NCBI gene2go

`https://ftp.ncbi.nlm.nih.gov/gene/DATA/gene2go.gz` (multi-GB; NCBI hosts
are reachable when g:Profiler/EBI are not). Key on NCBI GeneID taken from
the GTF's `db_xref "GeneID:..."` — no ortholog/symbol mapping needed for
non-model species; filter the species tax_id (macaque = 9544).
Columns: `#tax_id, GeneID, GO_ID, Evidence, Qualifier, GO_term, PubMed,
Category` — Category is index 7, NOT 6 (PubMed sits at index 6 and
parses as a plausible-looking category token if you mis-index).

## Term filters and reporting

- Test one-sided hypergeometric per term, BH within namespace; term size
  5–500 in the universe.
- Require ≥ 2 query genes per term (counted AFTER annotation mapping).
  At small query sizes a single annotated gene in a 5-gene term produces
  dozens of "significant" singleton terms — artifacts, not findings.
- Report significant terms only, with hit counts over query and universe;
  wording is "genes near X are enriched in term Y (GO:id, k/K, q)", never
  "pathway/program activated".

## Pitfall — reference-DB download races the analysis

Large annotation downloads finish while earlier steps are still running.
Before parsing, confirm the gzip reads to EOF (or size is stable); if an
analysis could have raced the download, re-run it against the complete
file and diff the output tables before trusting the numbers.
