# TE / MEI classification workflow (RepeatMasker + Dfam)

Applies to the sv module's MEI analysis (`mei_analysis.py`,
`utils/mei_plot.py`) and any RepeatMasker/Dfam-based TE classification.

## Naming systems differ — know which one you are looking at

- **Dfam export** (famdb.py output, e.g. `mouse_te_lib.fa`): `MERVL`,
  `MERVL_2A`, `ETnERV`, and L1 split into fragment models
  (`L1MdA_I_3end/_5end/_orf2`).
- **RepeatMasker `.out`** ("matching repeat"): RM 4.x renames `-lib`
  entries to RepBase-style spellings (`MERVL` -> `MERVL-int`,
  `IAP-d` -> `IAP-d-int`, `ETnERV` -> `ETnERV-int`) and collapses L1
  fragments to the parent (`L1MdA_I_3end` -> `L1MdA_I`). Simple-repeat /
  low-complexity hits (`(T)n`, `A-rich`) are RM-internal names, not
  library entries.
- **RepBase FASTA**: a third spelling set (`MERVL_LTR`, `MT2_MM`,
  `IAPEZI`).
- **GENCODE/UCSC rmsk GTF** uses the SAME spelling as RM `.out` output.

Rule: join annotation tables on class/family, never on name alone;
exact-name matching (bucket subfamily lists) must list BOTH Dfam and
RM-output spellings. Audit name overlap against the actual data before
trusting any name-level join.

## Curated species export is the accurate classification path

- Pure `-species` staged search misclassifies fragment queries of
  stage-specific families (e.g. MERVL is stage-70-only; internal
  fragments get preempted by early-stage weak hits of related families
  at 20%+ divergence). Export + `-lib` gives a global best hit AND the
  species-specific cutoffs.
- Command (RepeatMasker's own famdb.py):
  `famdb.py -i <famdb_dir> families '<Species>' --curated
  --ancestors --descendants --include-class-in-name --stage 80
  -f fasta_name`
- A FamDB directory = ROOT h5 (carries Taxonomy; ships with RepeatMasker
  as `dfamNN_full.0.h5`) + partition h5 files + `rmlib.config`
  (`famdb_files` map with sizes). famdb.py 2.0.x reads Dfam 3.9 fine
  once root+partition are combined; a partition alone fails with
  "requires exactly one root file".

## ins.fa.out parsing

- Rows are HITS, not sequences: the query column (`insNN`) is the
  insertion key; the trailing `ID` column is a hit counter with
  duplicates. ~1/3 of insertions have multiple hits (provirus
  internal+LTR segments, chimeras).
- Rows are variable width: C-strand lines carry an extra strand column,
  rows may end with `*`, names may contain `/`. Parse RIGHT-anchored:
  skip `*`, land on ID, walk left over the repeat-position block
  (digits and `(digits)`), then class/family, name (`rstrip('?')`),
  strand. Left-anchored or fixed-column parsing silently corrupts rows.
- Best hit per insertion = LONGEST COVERED SPAN (`end-begin`), not max
  SW score — insertions are fragmentary and the longest span is the
  element's main body.
- Keep the query id (`rm_id`) as a column of the events table so
  multi-hit records can be reassembled (provirus structure:
  LTR-internal-LTR); without it the `.out` join is only implicit
  ordering.

## te_buckets config authoring (per-genome lists)

- Ordered list; FIRST matching bucket wins -> specific buckets before
  generic ones (MERVL before LTR).
- Only the FIRST non-empty level of a bucket participates in matching
  (subfamily -> family -> class); extra levels are dead config (a
  `class: ["LINE"]` next to `family: ["L1"]` never fires).
- subfamily matches exact RM repeat names, case-insensitive; family
  matches the class/family suffix (`SINE/Alu` -> `Alu`); class matches
  the prefix.
- Name == match semantics, never narrower (a family-keyed bucket named
  after one subfamily misleads readers about what is counted).
- `retro_fingerprint` marks the ACTIVE retrotransposon set for the
  polyA/TSD fingerprint figure — LTR members included (their polyA is
  expected negative, TSD positive; the figure documents that).
- Repeat-noise classes stay generic and are excluded from TE-only tables
  by CLASS, never by a hardcoded bucket name. Note RM `Simple_repeat`
  includes >6-bp-motif tandem repeats — "microsatellite" understates it.

## Differential outputs without replicates

- `supp_vec` assumes a 2-sample control-first merge (`10`/`01`/`11`).
- With no biological replicates, per-family Fisher exact + BH on
  specific-call counts is an EXPLORATORY ranking of "most different"
  (call-count imbalance, coverage noise included) — never present it as
  population significance; label outputs accordingly.
- Statistical power at low n is a hard floor, and it depends on the
  unit of the test: 2 replicates per group cap Mann-Whitney at p=0.333
  and t-test near 0.056 BEFORE any correction (so a per-locus test over
  millions of TE copies is unreachable — locus p-values cannot exist at
  this design size regardless of engine). Choose the testing unit
  (subfamily/family collapse) so n = replicates still clears the test's
  floor, and rank loci by effect size as a browsing shortlist instead of
  claiming locus-level significance.
