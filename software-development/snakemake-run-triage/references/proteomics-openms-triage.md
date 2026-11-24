# Proteomics / OpenMS TOPP Triage Notes

Runtime quirks of the OpenMS container chain (search engine -> rescoring ->
FDR -> protein inference -> quantification) for QuantMS-style workflows.
Complements `scientific-file-integrity.md` (file-level checks) with
stage-semantics checks.

## Stage semantics that determine where a failure belongs

- Rescoring in OpenMS 3.x is TWO steps: PSMFeatureExtractor (reannotates
  engine scores with extra features) then PercolatorAdapter. The
  search-engine -> PercolatorAdapter shortcut feeds raw engine scores and
  underperforms; do not remove the extractor step to "simplify".
- PercolatorAdapter `-out_pin` needs a `.tsv`-suffixed filename or it writes
  nothing (silent).
- FalseDiscoveryRate has no `-method` option (BH is fixed). For PSM-level
  filtering before protein inference use `-FDR:PSM <q> -protein false`;
  without `-protein false` it demands protein-level scores and fails.
- PeptideIndexing exits 13 on unmatched peptides by default. They can never
  enter FDR or quantification, so drop them:
  `-PeptideIndexing:unmatched_action remove`.
- The search step reports a top hit per spectrum regardless of quality: a
  high "matched" count is NOT evidence of identifications. The discriminating
  metric is the count of PSMs at q<=0.01 after rescoring.

## Label chemistry drives search modifications

- Labelled samples need the label as a FIXED modification in the search
  engine config or real peptides mass-mismatch and only unlabelled
  contaminants (keratins etc.) match. Typical sets:
  - TMTpro/TMT16: `Carbamidomethyl (C)`, `TMTpro (K)`, `TMTpro (N-term)`
  - TMT6/10: same shape with `TMT6plex (...)`
  - label-free DDA and DIA: `Carbamidomethyl (C)`
  - variable in all cases: `Oxidation (M)`
- Diagnostic fingerprint of a missing label mod: matched PSMs are
  contaminants, ExpMass-CalcMass deltas cluster near 0 (the unlabelled
  form), and percolator learns almost nothing (q-values ~1).
- Labelling method is derivable from the quantification method (tmt ->
  labelled; lfq/dia -> label-free), so the workflow config layer should
  supply these defaults instead of relying on hand edits per run.

## Known TOPP parameter renames (2.x -> 3.x)

Build commands from the tool's `--helphelp` inside the run container, never
from older docs. Verified renames/removals:

- PercolatorAdapter: `-train_FDR`/`-test_FDR` -> `-trainFDR`/`-testFDR`;
  `-feature` does not exist (features come from PSMFeatureExtractor).
- FalseDiscoveryRate: no `-method`; use `-FDR:PSM`, `-FDR:protein`,
  `-protein`.

## Option namespaces: TOPP-level vs `-algorithm:` subsection

An OpenMS CLI option's full token includes its owning section: TOPP-level
(`-greedy_group_resolution`) or a subsection (`-algorithm:psm_probability_cutoff`).
`--helphelp` groups options by section — copy the token exactly as printed;
the right name with the wrong prefix is rejected as `Unknown option(s)
'[-algorithm:x, ...]' given. Aborting!` (exit 6 + usage dump). Verified
traps:

- Epifany: `greedy_group_resolution` is TOPP-level
  (`-greedy_group_resolution`), not `-algorithm:greedy_group_resolution`.
- Epifany 3.1 has NO `-algorithm:method` (Bayesian inference only): a config
  `method` key must not be blindly forwarded as a flag — map config keys to
  flags explicitly and error on unsupported values instead of passing them
  through.

## pepXML -> idXML conversion (MSFragger output into OpenMS)

- MSFragger pepXML names its enzyme `stricttrypsin` in `<sample_enzyme>`.
  OpenMS EnzymeDB has no such entry, so IDFileConverter aborts while loading
  with `Error: Unexpected internal error (the element 'stricttrypsin' could
  not be found)`. Rewrite `name="stricttrypsin"` to `name="Trypsin"` on a
  staged copy before conversion — the `<specificity cut="KR">` element keeps
  the actual cleavage semantics, and the upstream pepXML stays byte-identical.
- IDFileConverter infers BOTH input and output types from the file extension.
  `-out_type` exists (use it for `.tmp` staging outputs); `-in_type` does NOT
  exist in OpenMS 3.x, so staged inputs must carry a real suffix
  (`x.sanitized.pepXML`, never `x.tmp`). PeptideIndexer tolerated a
  `.tmp`-suffixed idXML input, but do not rely on that leniency.
- Expected non-fatal warnings when loading MSFragger pepXML: `No modification
  description given. Trying to define by modification mass.` Conversion still
  succeeds; verify by counting `<PeptideHit` in the output idXML.

## Primary MS run path: the hidden idXML contract

- `IDMapper ... Error: Unexpected internal error (No MS run path annotated
  in ProteinIdentification.)` means the idXML lacks the primary MS run path,
  stored in idXML as a `<UserParam type="stringList" name="spectra_data"
  value="[<mzML path>]"/>` child of `<ProteinIdentification>`. Engines with
  native mzML input (CometAdapter etc.) set it; pepXML -> idXML conversion
  does NOT, even with `-mz_file`/`-mz_name`.
- Empty run path gets serialized by later OpenMS tools as
  `spectra_data ... value="[]"` — that is the tell-tale signature to grep
  for when scoping this failure.
- Fix at the conversion boundary by injecting the UserParam after the
  `<ProteinIdentification ...>` opening tag. Delete-before-insert: MetaInfo
  keys are last-wins, so a file carrying both a real entry and a leftover
  `[]` silently re-empties the run path. The injected value round-trips
  unchanged through PSMFeatureExtractor/PercolatorAdapter/FalseDiscoveryRate/
  Epifany (verified) — annotating once at the boundary is enough.
- pepXML -> mzid -> idXML round trip yields `spectra_data value="[UNKNOWN]"`
  and drops PeptideEvidence positions — do not use it as an alternative.

## Engine choice follows acquisition mode

- DDA (tmt/lfq): comet / MSGFPlus / SageAdapter all fine.
- DIA: wide-window mixed spectra need a DIA-capable engine (sage via
  SageAdapter with wide precursor tolerance windows); DDA engines on DIA
  data yield garbage without erroring.

## One bad sample in a batch: pipeline bug vs bad injection

When ONE sample has ~10x fewer PSMs than siblings and everything else is
normal, work this checklist before touching the workflow:
1. Rule params: diff the generated tool param files between the bad sample
   and a good sibling (byte-identical = search config exonerated).
2. Per-scan TIC profile of the mzML (median TIC in 10 scan-index bins +
   first-2000-scan comparison): a run that starts identical to siblings but
   collapses mid-run is a bad INJECTION, not a conversion bug.
3. Structural metadata (precursor m/z ranges, charge calls, isolation
   window offsets, collision energy) — if identical to siblings, the
   instrument method was the same; the deficit is in signal, not settings.
4. Corroborating tells of a weak injection: fewer MS2 scans than siblings
   despite a run of full length (more MS1 filling = AGC starving), a bigger
   raw file with FEWER, smaller centroided scans (detector recording mostly
   profile noise), PSM hits present in every scan region but 10x rarer
   (uniform degradation, not truncation).
- Verdict framing: the search pipeline cannot recover identifications for
  reporter-poor, fragment-poor spectra; a uniformly degraded run is an
  acquisition-level quality problem (spray instability / carryover /
  column end-of-life), and the fix is re-acquisition or exclusion, not a
  parameter change. First ~2000 scans matching siblings rules out
  converter/RAW-parsing damage — the file faithfully reflects a weak run.

## TMT multi-plex merging: FileMerger collapses per-plex maps

- Per-sample isobaric consensusXML (IsobaricAnalyzer+IDMapper) has 16 maps
  (one per TMT channel), `map name` = the sample mzML path. FileMerger on
  N plexes merges same-id maps into 16 maps named `mergedConsensusXMLFile`
  — sample identity is LOST at merge time. Downstream consequences:
  ProteinQuantifier CSV gets 16 abundance columns (channels) instead of
  N*16 (sample x channel) — the numbers are a per-channel mixture across
  all plexes and unusable for between-plex statistics, even though the CSV
  "looks fine" (right row count, nonzero values). mzTab export aborts with
  "PSM ... does not map to an MS file registered in the quantitative
  metadata"; MSstatsConverter aborts because design Spectra_Filepath can
  never match `mergedConsensusXMLFile`.
- An IDMerger-merged protein-groups file (pairwise, NOT one call with many
  -in files — that mis-parses arguments) restores the "Protein group
  quantified that is not present in inference data" path, but does NOT fix
  the sample-identity collapse.
- Real fixes: per-plex map renaming with unique ids/names before merging,
  OR keeping per-plex quantification tables and concatenating outside
  OpenMS, OR upgrading OpenMS. Verify any merged output by counting
  abundance columns / map names BEFORE calling a result deliverable.
- TMT runs also require an experimental design file (Fraction_Group per
  plex, Label per channel, MSstats_Condition/BioReplicate columns) for any
  MSstats output; design Spectra_Filepath must equal the map names in the
  consensusXML it is checked against.
- Working alternative (implemented and verified per-plex on real data):
  skip merging entirely — run ProteinQuantifier per plex on its own
  mapped.consensusXML + its own Epifany output (`-protein_groups` per run
  works without any IDMerger gymnastics), then stack the per-plex CSVs into
  one long table (plex, sample, channel, protein, abundance) outside OpenMS.
  Each plex keeps full sample identity and the channel order maps to
  abundance_1..N in IsobaricAnalyzer's fixed order (tmt16plex: 126,
  127N, 127C, ..., 134N). Low-ID plexes legitimately produce 0 quantified
  proteins at top:N>=3 (ProteinQuantifier needs >=N peptides) — treat an
  empty per-plex table as a data-quality outcome, not a pipeline failure.

## TMT aggregation: ProteinQuantifier / mzTab / MSstatsConverter

- `ProteinQuantifier ... Error: Unexpected internal error (Protein group
  quantified that is not present in inference data.)` on a multi-sample
  merged consensusXML means the quantified groups cannot be matched to the
  per-run protein annotations in the map. Pass Epifany's output explicitly:
  `-protein_groups <merged protein idXML>`. Without it, single-sample input
  may still work, which misleads — the failure only appears once samples are
  merged.
- Merging the per-sample protein idXMLs: a SINGLE IDMerger call with many
  `-in` files mis-parses arguments (`Error: File not found (the file '1000'
  could not be found)`) while 2–3 files work — do not debug the filenames,
  switch to pairwise tournament merging (25 files -> 24 two-file IDMerger
  calls -> 1 final). Run order in the merged group file does NOT matter:
  IDMerger re-orders runs by date, but quantification matches groups via
  `spectra_data` paths, not order (verified on a full 25-sample run).
- TMT merged consensusXML structurally CANNOT serve PSM-attributed exports
  on OpenMS 3.1: FileMerger folds the per-sample 16 TMT channel-maps into
  ONE 16-channel mapList (`name="mergedConsensusXMLFile"`), erasing which
  file each quantified feature came from. Consequences: `ProteinQuantifier
  -mztab` aborts with `PSM <nativeID> does not map to an MS file registered
  in the quantitative metadata`, and MSstatsConverter rejects the map
  because its design `Spectra_Filepath` can never match
  `mergedConsensusXMLFile`. Offsetting map ids before merging does NOT help
  (FileMerger merges the channel dimension by position). The protein-level
  outputs DO work: `-out` CSV (protein table) plus the consensusXML — make
  those the deliverables, or upgrade OpenMS for mzTab; do not burn time
  trying to make `-mztab` pass on this build.
- MSstats for TMT additionally requires an experimental design file:
  `Params.workflow.expdesign` must be set (empty string = the msstats rule
  refuses to run by design). Required columns: `Fraction_Group, Fraction,
  Label, Condition, Bioreplicate, Mixture, Sample, MSstats_Condition,
  MSstats_BioReplicate, MSstats_Mixture, MSstats_TechnicalReplicate,
  Spectra_Filepath` — one row per (fraction group, channel), Label as the
  INTEGER label id (126..141 for TMT16, not `127N`-style names: the parser
  int-converts it). Iterating the format against MSstatsConverter's error
  messages takes one attempt per missing column — get the header right on
  the first try. NOTE: on OpenMS 3.1 the merged consensusXML cannot satisfy
  this check at all (map names are `mergedConsensusXMLFile`), so MSstats for
  TMT on this build is only viable after an OpenMS upgrade or via the
  per-plex long-table route with a converter written outside OpenMS.
