# MEI (mobile element insertion) analysis from long-read SV VCFs

Depth for analyzing germline insertion-mediated transposition from
pbsv → SURVIVOR merged VCFs (PacBio HiFi / fiber-seq). Workflow order,
commands, expected failure rates, and the interpretation traps.
Method-explainer docs requested as deliverables (why polyA/TSD mark
L1-mediated insertion, the detection algorithm) live beside the scripts
in `modules/sv/bin/utils/` as topical READMEs (`README_polyA_TSD.md`,
cross-linked from MEI_METHODS.md), not in the output tree.

## Input substrate: the ALT column carries the inserted sequence

pbsv writes the full inserted sequence into ALT (kept by SURVIVOR merge
as REF=A, ALT=A<inserted>), so classification needs NO re-mapping to the
reference: parse the ALT, trim the shared REF prefix, and the remainder
IS the insert. Symbolic `<INS>` records (rare post-merge) are dropped —
count them, don't chase them. Sample support comes from the INFO
`SUPP_VEC` bitmask: with controls merged first, `10`=control-specific,
`01`=experiment-specific, `11`=shared (bits scale with sample count).

Length pre-stratification carries the biology before any tool runs:
~100-500bp = SINE/Alu window, ~1-6kb = L1/SVA fragments, >=6kb =
potentially full-length L1. Report the length histogram per SUPP_VEC
group FIRST — it frames everything after.

## Classification: RepeatMasker with a species `-lib`

Run RepeatMasker on the extracted FASTA with the species TE consensus
library (`-lib <species>_te_lib.fa`), NOT `-species` (FamDB partition
trap, see genomics-custom-genome-triage.md). Flags that work:
`RepeatMasker -no_is -s -pa <threads> -lib <lib> -dir <workdir> ins.fa`.
`-no_low`/`-nolow` DO NOT EXIST in current builds — passing them shifts
argparse's positional parsing and the error names `libdir` instead of the
real culprit. Scale: ~67k sequences / 42 MB finishes in ~20 min at
`-pa 12`; schedule it backgrounded with completion tracking.

Parsing the `.out` file: DO NOT use fixed column indexes — rows are
variable-width (a `C` complement marker and unnamed-family rows shift
the field count between 13 and 16), and DO NOT left-scan for the first
token containing `/` either: repeat NAMES can carry a slash themselves
(`ALR/Alpha` satellites in FamDB-derived libraries), so the name's slash
wins the anchor and every field shifts one left — the strand marker
(`+`/`C`) gets recorded as the repeat name and the rows silently land in
the `other` bucket (6k+ mislabeled satellite rows in one macaque run).
Parse RIGHT-ANCHORED instead: land on the trailing ID column (last
token; the ID may carry an attached `*`), walk left across numeric and
parenthesized-numeric tokens (the `(left)` column can be NEGATIVE,
`(-1)`), then the first non-numeric token is the class/family, one left
the repeat name, one further the strand. Sanity-check the parsed label
column for structural impossibilities (strand symbols, bare coordinates,
or `LINE/L1 (0)` as a NAME means the columns are wrong, not the data) —
and sweep SIBLING buckets, not just the queried one: the asked-about
bucket can be correct while a neighbor hoards the mis-parsed rows.

Parser-fix reruns are cheap: gate RepeatMasker on its own output file
(reuse `ins.fa.out` when present, run only when absent) and seed the
scratch rerun dir with a copy of the cache — the rerun drops from ~20
min to seconds and re-validates the FULL parse (parsed-row count + zero
impossible labels). Delivered mei trees keep `repeatmasker/ins.fa.out`
beside the events TSV precisely for this audit path.

Family bucketing is SPECIES-DRIVEN and must be parameterized, never a
hard-coded vocabulary: mouse has no Alu/SVA (primate-specific) — its
active vocabulary is MERVL/MT2 (the totipotency/2C headline), IAP/ETn
(ERV-K), B1 (family `Alu`), B2/ID (families `B2`+`B4`+`ID` — family
tokens match the class/family suffix exactly and real Dfam/RepBase
exports never label these `tRNA`; a `tRNA` token matches zero rows, and
omitting B4/ID silently leaks them into `other`), L1; a primate-preset
bucket list on mouse data silently files ~100% of events into
other/unclassified and the figures show every real family as zero.
Bucket MERVL by consensus NAME and keep the strict element apart from
its neighbors: MERVL proper = `MT2_Mm` (its LTR) + `MERVL-int`
(internal; Dfam name `MERVL`) — exactly those two consensuses;
`MERVL_2A(-int)` is a separate full-length family and
`MT2A`/`MT2B1`/`MT2B2`/`MT2C_Mm` are other MT2-type solo LTRs, so give
them their own bucket and merge only deliberately. Resolve membership
questions against Dfam (`https://dfam.org/api/families?name=<NAME>&format=full`
— title, classification, and RepBase alias distinguish LTR, internal,
and separate families), never from name similarity. Wire bucket definitions as an ordered
profile — `{name, subfamily, family, class}` dicts plus flags
(`retro_fingerprint` puts a bucket into the polyA/TSD figure — set it
ONLY on non-LTR retrotransposon buckets; flagging an LTR bucket makes
the figure report mechanism-inapplicable "no polyA" as if it were a
data problem); matching is EXACT
and case-insensitive at the FIRST non-empty level (subfamily = RM
repeat NAME, family = class/family suffix after the slash, class =
prefix), first matching bucket claims the event, `catch_all:
classified/unclassified` buckets mop up — passed via the workflow
config (a preset name or the inline list), defaulted per genome key in
the orchestrator's node.py, recorded into mei_summary.json, and read
from there by the plot code so figures carry every profile bucket as a
slot (zero-count buckets stay visible labelled 0) with the legend
outside the axes (an in-axes legend overlaps log-scale bars). Matching semantics trap: because matching is exact, `subfamily: ["L1"]` can
NEVER hit real names like `L1_Md_A`/`SVA_A`/`IAP-dIAP1-int` — buckets
for families whose members carry subfamily suffixes must match at
family level (`family: ["L1", "LINE"]`), and only prefix-free names
(`B1_Mus1` in a `subfamily` list) belong at subfamily level. Subfamily
lists must ALSO enumerate every suffix variant explicitly (`MT2B`
matches neither `MT2B1` nor `MT2B2`) and cover BOTH naming schemes for
one consensus — the RepeatMasker output layer renames lib entries
(`MERVL` vs `MERVL-int`; see the library-content section) — so harvest
candidate
names from BOTH the te_lib headers and the repeat names actually
present in the run's `ins.fa.out` before finalizing a list.

Audit a bucket profile against a delivered run WITHOUT re-running
anything: re-bucket `mei_events.tsv` rows
(`te_repeat`/`te_class`/`te_family`) with the same first-match logic in
a one-off script and compare per-bucket counts against
`mei_summary.json`. When a bucket is unexpectedly empty or a catch_all
is bloated, tabulate `te_repeat` name counts first — the name inventory
shows which variants the name lists missed, and the re-bucket shows what
a config fix will change before anything is edited.

## The TE consensus library itself can be the silent failure

Before debugging bucketing or RepeatMasker flags, CHECK THE LIBRARY
CONTENT: dump the library headers and grep for the species' sentinel
subfamilies (mouse: L1Md/B1_Mm/B2/IAP/ETn; primate: AluY/L1HS/SVA).
A wrong-branch library — built from only ancestor-level Dfam clades
(Amniota/Vertebrata families like 7SLRNA/AmnSINE1/CR1, header `@
Vertebrata` instead of `@Mouse`/`@Rhesus`) — classifies every real
insertion as Simple_repeat/Low_complexity noise with NO error
e anywhere; fingerprint counts collapse to zero. This arises when a
species library was built with a pre-commit/debug version of the
extraction script and never rebuilt after the script landed (sibling
species libraries built later are fine) — so ALSO diff the library
mtime against the extraction script's commit date when one species
behaves insanely and its siblings do not. Guard both ends: the builder
refuses to write a library missing any sentinel group, and the consumer
warns (with the rebuild command) when the `-lib` FASTA lacks them.
Sentinels are a lineage-branch check, not a checksum — sequence-level
corruption needs deterministic rebuild + md5 comparison. Dfam records
families at MIXED lineage depth (root → species level, multi-to-many
via clades/thresholds); a correct species library is the UNION over the
full lineage path, and RepeatMasker `-species` cannot replace it when
the container ships only famdb partition 0 (root-only, "Taxon X is not
defined in the current FamDB partitions") — the small curated `-lib`
FASTA (MB-scale vs the ~57GB full h5) is the right architecture.

The repeat NAMES in a delivered `ins.fa.out` never map one-to-one onto
the te_lib headers even when exactly that library ran: the RepeatMasker
output layer rewrites names — appending `-int` to internal-region
consensuses (`MERVL`→`MERVL-int`, `IAP-d`→`IAP-d-int`), collapsing
fragment-model suffixes to the parent name
(`L1MdA_I_3end`/`_orf2`→`L1MdA_I`), keeping others verbatim (`MT2_Mm`,
`IAPEz-int`, `B4`) — and always annotates its own
simple-repeat/low-complexity consensuses (`(TTTTT)n`, `A-rich`) that are
not lib entries. Out-name vs lib-header mismatch alone is therefore NOT
evidence of a stale cache or a swapped library. Establish provenance
before forcing a rerun: (1) the rule's receipt script written beside the
outputs (e.g. `sv_mei.sh`) records the exact command incl. `--te-lib`;
(2) the rule log distinguishes a fresh run from `reusing cached
ins.fa.out`; (3) `stat` the library — ctime == mtime proves it was never
replaced since the run (`cp -p`/`rsync -a` preserve mtime, never ctime);
(4) reproduce the tool's naming with a self-match probe in the SAME
container (`apptainer exec --bind /data/16T <sif>`, the run's exact RM
flags, queries = the lib's own consensuses) — if the probe writes the
same names the `.out` carries, the library is exonerated (the wrapper's
cosmetic `Duplicate specification "libdir=s"` warning is not a failure).
The runner DOES reuse a cached `ins.fa.out`, so after a genuine te_lib
swap force a fresh RepeatMasker (remove `ins.fa.out`) — gate that on the
provenance check, not on name-style diffing, which always disagrees
under this RM build.

## Fingerprints: polyA and TSD — expect LOW hit rates, that is normal

Why they mark L1-MEDIATED insertion (the question users ask about the
fingerprint figure): insertion is by TPRT — L1 ORF2p nicks a T-rich
target, the RNA's polyA tail anneals to the nick and primes reverse
transcription (so the tail is copied into the insert), and repair
duplicates the flanked target segment (the TSD). Alu/SVA are
non-autonomous and hijack L1 ORF2p in trans, so the same two
fingerprints mark all three families; LTR/DNA elements move by other
mechanisms and are excluded from fingerprint detection/plotting by
design.

- polyA tail: A-rich run >=12bp or >=90% A in the last 60bp. Merge/pbsv
  truncation of ALT ends caps detection — a low rate is NOT evidence
  the insert is not a TE. Measured (macaque 1v1): Alu ~40%, L1 ~21%,
  SVA 0% (n=20). The Alu>L1 gap is methodological, not biological:
  ~300bp Alu inserts are recovered whole with the 3' tail, while L1
  inserts are mostly 5'-truncated and long ALTs get truncated by the
  caller — never present the family gap as differential
  retrotransposition.
- TSD (target site duplication): the k-mer (7-20bp) immediately 5' of the
  breakpoint must equal the k-mer immediately 3'. Coordinate
  convention: VCF POS is the 1-based anchor; the insert sits between
  POS and POS+1; pysam fetch is 0-based half-open — fetch up to `pos`
  for upstream, from `pos` for downstream. Expect FEW hits (measured
  ~1%): besides the reference-difference cause (the reference already
  carries the ancestral state at most loci, so the flanking
  duplication is not visible), INS breakpoints from pbsv/SURVIVOR are
  fuzzy by bp-to-tens-of-bp and a 1bp offset breaks the exact k-mer
  match; the few TSDs that do fire are mostly A/T homopolymers. Treat
  TSD as a specificity filter, never a recall filter: the polyA panel
  is the primary evidence, the TSD panel is a confirmatory lower
  bound.
- Recomputing fingerprint rates from mei_events.tsv: the `tsd` column
  is NaN (not "") when undetected — `astype(str) != ""` counts the
  string 'nan' as present and returns 100%. Mirror mei_plot.py's
  `_clean_str` semantics (fillna("") / drop 'nan'); for polyA compare
  `astype(str) == "True"` since the column mixes bool and None.

## Context annotation

Load gene GTF (gene rows for body, exon rows for exonic) and a reference
rmsk TE BED lifted to the assembly. Per insert: exon / intron /
intergenic + whether it falls INSIDE a pre-existing TE region
(TE-into-TE = mostly neutral; unique-sequence insertion = higher impact
candidate). Exon insertions are the headline functional-disruption
list; full-length L1 candidates (family=L1 AND SVLEN>=6000) are the
active-element list — both deserve dedicated output tables.

## Interpretation trap: n=1 per group is polymorphism, not biology

FIRST confirm the design from the merged VCF itself: `grep -m1 '^#CHROM'`
returns the sample columns and `supp_vec` unique values give the group
structure (`10`/`01`/`11` for a 1v1) — faster and more authoritative than
reconstructing it from configs.

With ONE sample per group (1 youth vs 1 aged), "group-specific" TE
insertions (tens of thousands per side in a macaque 1v1 merge — Alu
~16k/side, L1 ~2k/side) are individual
POLYMORPHISMS unless replicated — primate populations carry hundreds to
thousands of MEI polymorphisms per individual. The symmetric-count
signature (Alu 16.4k vs 16.8k, L1 2.0k vs 2.0k) is itself the finding:
no directional shift. State this in every report; the deliverable for
n=1 is the method plus candidate lists (full-length L1, exon insertions),
and the framework must accept >=3-per-group reruns unchanged (SUPP_VEC
bits scale automatically).

When the user reacts "too many insertions for an evolutionarily
conserved species", answer with two numbers, not reassurance:
- **De novo rate vs segregating load:** pedigree-measured de novo MEI is
  ~1/40 births (Alu) and ~1/63 (L1) — Feusier et al., Genome Res 2019,
  doi 10.1101/gr.247965.118 (26 de novo MEIs in 437 births). Tens of
  thousands of differences between two individuals are therefore
  standing variation; population anchors: gnomAD-SV PMID 32461652
  (433,371 SVs across 14,891 genomes; purifying selection against
  coding-disruptive SVs), 1000G-SV PMID 26432246, Brouha PNAS 2003 doi
  10.1073/pnas.0831042100 (~44% of full-length L1s
  presence/absence-polymorphic). Macaque is MORE active than human:
  four currently active Alu lineages (Han et al., Science 2007, doi
  10.1126/science.1139462; rhesus genome consortium PMID 17431167).
  When asked for literature support, retrieve and verify each anchor's
  abstract before listing it (biomedical-literature-search skill; eutils
  by PMID avoids the phrase-quoting trap).
- **Conservation shows as POSITIONAL depletion, not lower counts:**
  compute the merged exonic fraction of the reference GTF (merge exon
  intervals, divide by genome size) and compare with the observed exonic
  insertion fraction — macaque T2T 1v1: exons ~3.7% of the genome vs
  ~0.06% of MEIs ≈ 57x depletion. That fold is the conservation signal
  to report; inter-individual COUNT differences were never going to
  carry it at n=1.

## Insertion dating (transposition timing) from the divergence column

When the question moves from "which inserts" to "when did they transpose"
(转座时间), the substrate already exists: RepeatMasker `.out` field 1
(`div.`) is the inserted copy's substitution divergence from its family
consensus — a new copy is near-identical to its source template and
accumulates neutral substitutions afterwards, so div is the age proxy
(an UPPER bound: it also contains the source template's own divergence
from the library consensus). Write the analysis into a NEW sibling subdir
(e.g. `mei/te_age/`) — never append columns to the delivered events TSV.

- **Recover div without re-running anything:** the events TSV carries only
  the best hit's name/class/coverage — re-parse `ins.fa.out` with the
  right-anchored parser above (div is field 1, a plain float) and re-join
  by ORDER: `ins.fa` sequence i (`ins{i}`) is the i-th events row with
  `ins_len >= min_len`, in VCF record order. Then VERIFY the join with an
  independent key: the best-hit repeat name recomputed from the parsed
  hits must equal the events TSV's `te_repeat` on EVERY row (target zero
  mismatches; a single mismatch means the order assumption is wrong —
  never proceed on an unverified positional join).
- **Per-insert divergence:** average over ALL hits sharing the best hit's
  repeat name, weighted by aligned span — 5'-truncated L1 copies fragment
  into several hits of the same subfamily, and a single-hit div
  overweights whichever fragment RM listed first.
- **Clock math:** JC-correct (p = div/100; reject p >= 0.7 — LTR/DNA at
  ~20% raw div is saturated and their absolute dates are meaningless),
  then T = JC/(2μ). Report a sensitivity grid over μ (primate neutral
  rate 0.8-1.5e-9/site/yr), never a single-date column. Group
  comparisons and subfamily orderings are rate-FREE — those are the
  results that stand; absolute Myr is orientation only.
- **Validate the clock on the data itself before interpreting:** median
  div per subfamily must reproduce the known phylogeny (AluY < AluYm1 <
  AluYf1 << AluS; L1P3 < L1PA5 < L1P2 < L1M; HERVK the youngest LTR). If
  it does not, the parse or the join is wrong — fix that before reading
  any biology.
- **Expected result shape in a germline group comparison:** group-specific
  insertions show INDISTINGUISHABLE divergence distributions between
  groups (MWU/KS) — they are old private polymorphisms, not transposition
  that happened during the treatment/aging window; shared insertions are
  significantly OLDER (alleles shared by two individuals have segregating
  longer). Both signatures are sanity checks that the dating works. Near-
  zero counts under div<1% confirm no recent activity — never present
  "group-specific" MEIs as age/treatment-related NEW events.
- **Resolution limit — name the design change, don't script around it:**
  the divergence clock cannot resolve somatic/very-recent insertions
  (needs div < 0.1%, below the consensus-vs-source floor). For
  within-lifetime transposition use read-depth/VAF mosaicism — which the
  SURVIVOR merged VCF has already LOST (DR collapsed to presence/absence;
  go back to per-sample pbsv VCFs or count spanning molecules in the
  fiber BAM) — plus methylation state of the new copy (Fiberseq 6mA/5mC:
  new inserts are not yet methylated) and tissue/single-cell comparison.
- **Resolve group labels before naming them biologically:** SUPP_VEC bits
  index VCF COLUMNS, not biology. The comparison definition lives in the
  project's raw.json `Params.sv.comparisons.<name>`
  (control_samples/experimental_samples) and VCF sample columns are
  BioSample names — map them via each sample's deepvariant.log ("Using
  sample name ... BioSampleN") before writing youth/aged-style labels,
  or every conclusion can be silently inverted.

## Tool-documentation claims are verified in the module's own container

When a README claim is about TOOL BEHAVIOR (detectable size ranges,
hard cutoffs), "official docs say X" is the hypothesis and the deployed
container is the arbiter: the config's env map names the SIF path
(e.g. `/data/16T/Database/env/<tool>/<tool>.sif` — env images live in
the Database env tree, NOT in the repo), and the delivered output's own
provenance (`##source=` in a VCF header, receipt scripts) proves which
version produced it. Write one analysis script (parse INFO SVLEN per
SVTYPE, min/median/max), run it via
`apptainer exec --bind <data root> <sif> python <script>` (bind a
scratch dir for the script), and report observed floors/ceilings beside
the official range. pbsv 2.11.0 measured this way: INS/DEL hard floor
20 bp (matches the official range); DUP floor 15 bp and DUP/INV beyond
the official max (subtelomeric mega-DUPs, >80 kb INVs) — official
ranges are the "most effective" window, not cutoffs, so downstream
filters must enforce their own SVLEN thresholds. BND records carry no
SVLEN — count them separately, never in a length table. DEL SVLEN is
NEGATIVE in pbsv VCFs — take abs() before any range stat.

## Species-aware enrichment routing

gseapy/Enrichr supports ONLY human/mouse/yeast/worm/fly/fish — probe
with `gseapy.get_library_name(organism=...)` before wiring a species.
Macaque gene SYMBOLS match human libraries well (human-symbol-named
orthologs), so gseapy+human is a workable fallback, but the first-class
route is clusterProfiler: `org.Mmu.eg.db` for bitr(SYMBOL→ENTREZID) and
enrichGO, `organism="mcc"` for enrichKEGG (hits KEGG REST directly).
Expect ~40% symbol mapping loss for macaque (symbols absent from
org.Mmu) — log the mapped count. Check the container actually ships the
OrgDb before committing a rule to it.
