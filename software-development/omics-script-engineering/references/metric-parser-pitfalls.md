# Metric Parser Pitfalls (tool-output → table extractors)

For bin scripts that parse a tool's stdout/metrics file into named columns
(qc_summary-style aggregators, report table builders). Two silent-failure

classes dominate; both leave the table plausible with columns just missing.

## 1. Prove EVERY declared column against the real producer output

A parser regex that never matches is not an error — the column silently

drops to NA. Before writing (or trusting) a parser:

1. Obtain a REAL output file from a completed run (`find <output root>
   -name '<pattern>'`), never a hand-typed sample from memory — formats
   drift across tool versions (e.g. samtools flagstat labels: `in total`,
   `paired in sequencing`, `with itself and mate mapped`, `with mate
   mapped to a different chr (mapQ>=5)`).
2. Import the parser and run it on the real file; assert EVERY whitelist
   field comes back non-empty, not just the first few:
   `python3 -c "import sys; sys.path.insert(0,'bin'); from x import parse_y; print(parse_y(dir,sample))"`
   A 13-field whitelist returning 5 fields is a silent 60% loss.
3. Fix shape mismatches at the NORMALIZATION layer (label→key alias map),
   not by shrinking the whitelist — the whitelist documents intent.

## 2. Same-format lines with and without the trailing block

Regexes anchored on a trailing `(...)`/`(pct%)` block silently skip the
lines that lack it. samtools flagstat mixes both forms:

    87846430 + 0 mapped (100.00% : N/A)      # percent form
    86568576 + 0 primary                      # bare form
    43284288 + 0 read1                        # bare form

Match BOTH forms (try the percent regex, fall back to a bare
`n + n label` regex), and dedupe by keeping the FIRST hit per label so
`primary <X>` repeats don't shadow the plain `<X>` counter.

## 3. Keep derived metrics inside the parser

Derived columns (e.g. `mapped_rate = mapped/total*100`) must be computed
in the parser right where both inputs are known, so a missing input
skips only that cell — pushing derivation downstream spreads the
conditional and the tsv shows a raw count with no rate, which reads as
\"metric not collected\" instead of \"parser bug\".

## 4. Registry docs for metric tables

When a metric table becomes a deliverable, its column set must be
stably documented in a metrics.md beside the parser: one row per column
with 含义 / 计算原理 (exact source line + conversion) / 反映什么 /
typical range + threshold. Verify programmatically that every column any
parser can emit appears in the doc (import the parser module, union its
field whitelists, diff against the doc text) — the same silent-drop
failure applies to documentation. When a new stage joins an EXISTING
aggregator, update the stage table and metric rows in the same commit as
the parser — a doc that lags the parser by a commit still passes review
with a stale stage list.

## 5. Run-level (per-run table) stages inside per-sample parsers

An aggregator whose parsers are all per-sample (file per sample) will
meet stages that produce ONE table for the whole run (sexcheck-style
sexcheck.tsv: sample_id column + per-sample rows). Do NOT force the
per-sample file-shape (no `<sample>/<sample>_x.tsv` fake): the parser
reads the whole run-level table and returns only the queried sample's
row (tables are tiny; per-call re-read is fine). In the DAG-anchoring
layer this means anchor templates WITHOUT the `{sample}` placeholder
resolve to the single file — support that form instead of silently
skipping no-placeholder templates, or the stage loses its dependency
edge while still parsing fine.

## 6. Verify a pipeline claim against the run's receipts, not the code

Answering "what did this analysis actually use" (resources, filters,
flags — e.g. for methods text) must rest on the run's own execution
evidence, not the repo's current state: the VCF/BAM header
`##GATKCommandLine=` lines and `log/cmd/*.sh` receipts record what ran
WHEN (embedded dates), while a module .smk edited after the run
describes what the code does NOW. When they disagree the run is the
truth for results work; note the code drift separately. Close the audit
on the PRIMARY artifact, not the config: count FILTER-column flags in
the final VCF to prove a filter engaged, read the resource VCF's
`#CHROM` sample columns to count strains (archive web pages undercount —
the release file is authoritative), and check embedded tool dates before
citing numbers from a config template that may never have executed.
An exception the user may invoke: when they declare an executed run
wrong and specify the corrected design, write downstream text (methods,
thesis) to the FIXED design and treat the on-disk artifacts from the bad
run as superseded — flag any number still sourced from the old run so it
can be refreshed after the rerun. The overwritten wrapper `*.sh` beside
each output is the LAST run only; a receipt disagreeing with the VCF
header means a later attempt overwrote the wrapper.

## 7. Stratum-check aggregate counts before narrating group differences

An aggregate "group difference" computed over a mixed artifact set can
be an artifact of one stratum. Before writing any "group X shows more
<events> than Y" sentence, split the counts by the stratum that carries
a known artifact source and re-read the comparison per stratum:

classic case — CNVkit segment calls where ALL gain segments sit on
unplaced assembly contigs (GL*/JH* scaffolds, capture-coverage
artifacts) while real chromosomes carry zero gains in every sample; the
headline "TLSC 11.5 vs KSR 6.5 gain segments" dissolves to "no
chromosomal CNV in any sample" once segmented by
chr1..chrN/chrX vs unplaced (awk over the .cns: autosome+sex `$1 ~
/^chr[0-9]/` or `chrX` vs everything else, threshold from the burden
script, e.g. |log2|>0.3). Tables built from the aggregate must be
re-keyed with the stratified definition ("chromosome-level CNV") or
they contradict the corrected text; check whether a shared deviation
(same low-coverage chrX segments in all samples) is lineage background
before attributing it to the contrasted condition.
