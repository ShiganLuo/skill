# Variant × RNA-seq evidence grading (for 转录效应 sections)

Joint classification of somatic DNA variants (paired WES) with RNA-seq
variant calls, for thesis sections asking whether/ how variants are
transcribed. Paired RNA-seq is the enabling data; without it the section
degrades to variant-landing-site inference and must say so.

## Evidence grading (graded DR matrix — supersedes the plain A/B/C list)

Classify in TWO anchored tables, partitioned by which end detected the
variant; each table grades the OTHER axis per site. A flat A/B/C list
hides coverage effects and launders artifacts into Tier A.

- **DNA-anchored table**: anchor = WES PASS somatic sites (D axis fixed at
  D1); grade the R axis per site.
- **RNA-anchored table**: anchor = RNA calls passing the artifact chain,
  NOT in WES PASS (R axis fixed at R1); grade the D axis per site.

Per-axis codes, priority order, first match wins:

| code | criterion | meaning |
|---|---|---|
| 1 | this end's caller detected the site AND it passed review/artifact chain | call identity + trust (highest) |
| 2 | not called; AF≥0.02 AND alt>4 AND DP≥20 | numeric full pass — expressed |
| 3 | not called; AF≥0.02 AND DP≥20, alt≤4 | weak: VAF without alt depth |
| 4 | detected but the artifact/review chain REJECTED it | detected-but-distrusted quarantine |
| 6 | DP≥20 and AF<0.02 | covered wildtype — TRUE NEGATIVE (silent) |
| 5 | DP≤20 | depth insufficient — no information |

Prose-tier mapping: A = R1+R2; B = R6; U = R5; R4 = quarantined (artifact
stats only, never in a tier); C1 = D2/D3 (the only RNA-anchored class with
main-text standing); C2 = D6; C3 = D5; D0 = own-WES-germline/strain hit →
removed.

Derived metric: **expression penetrance = (R1+R2)/(R1+R2+R6)** per sample
and per group; R5 and R4 NEVER enter the denominator — with a plain
"covered-but-ref" B tier the ratio is silently driven by RNA coverage
depth (state DP thresholds and the R5 share in methods). Compare groups on
distributions/ratios (penetrance, RNA/DNA VAF ratio, ASE rate), never on
shared sites — somatic sites are largely sample-private and shared-site
counts leave no statistical room.

Rules that keep the matrix honest:

- **Quarantine detected-but-distrusted sites BEFORE the numeric ladder.**
  Artifact calls (strain SNP conflicts, splice-edge reads) often carry
  high AF and many alt reads; letting them fall through to numeric
  grading launders them into Tier A and inflates penetrance. In the
  source scheme code 4 exists only inside the shared-call table as a
  binary pass/fail marker; in an adapted design it becomes an explicit
  quarantine tier available on either axis.
- **Call identity outranks numbers (1 above 2), but a scientific pass-set
  rejects every artifact flag** — clinical pipelines count
  artifact-flagged calls (orientation/fragment/slippage) as pass; do not
  inherit that regime into research grading.
- **Dual-channel RNA evidence, OR for labels**: WASP-filtered pileup
  counting (ASEReadCounter / bcftools mpileup -T at anchored sites) OR
  RNA caller (Mutect2 RNA mode); report the two channels' agreement rate
  as QC. New anchors for the RNA-anchored table come ONLY from the caller
  channel — pileup has no call identity.
- **Unify threshold operators when adapting an in-house implementation**
  (≥ vs > on the same AF cutoff across branches is drift, not intent);
  defaults AF≥0.02 / alt>4 / DP≥20, revisit if the R5 share exceeds ~30%.
- **D0 quarantine (mouse)**: own-sample WES germline (AF≥0.20, DP≥10) ∪
  MGP strain SNP sites — strain homozygosity vs the reference genome is
  the dominant RNA-only artifact.

## C-tier filtering (mandatory, or reviewers will strike it)

- RNA editing: subtract RADAR / REDIportal / DARNED (mouse entries); drop
  A>G(I) sites.
- Splice artifacts: SplitNCigarReads is mandatory; drop sites within ±5 bp
  of exon boundaries or with insufficient anchored reads.
- Mapping artifacts: ENCODE blacklist, simple repeats, paralog regions;
  strand-bias filter.
- Matched normal RNA (e.g. parental line) subtracts RNA-layer background,
  mirroring the DNA-side matched-normal design.
- Tool convention: Mutect2 RNA mode or GATK RNAseq best practice
  (SplitNCigarReads + HaplotypeCaller); state thresholds in methods.

## Reuse before designing: grep the sibling workflow for an RNA caller

Before writing ANY new RNA calling step into a design, grep the RNA
workflow's subworkflow .smk for an already-wired variant module — an RNA
SNP-calling chain (markdup BAM → SplitNCigarReads → HaplotypeCaller →
VariantFiltration) may already exist as a wired module producing per-sample
filtered VCFs. If it exists, use its VCF as the rna-call-status source and
the RNA-anchored table's anchor (a germline caller supplies the needed
"visible in the transcriptome" detection identity; you are NOT doing RNA
somatic calling), and delete the new wrapper from the implementation list —
but verify the actual run emitted that output dir (a module being wired in
the subworkflow does not guarantee a given historical run produced it; if
absent, re-running just that rule is still zero new code). Two caveats when
reusing: (a) its AD/DP come from an un-WASP'd BAM — VAF MEASUREMENT still
needs the WASP-filtered pileup channel, only the call identity is reused;
(b) it does no strain/editing/splice filtering — that remains the artifact
chain's job.

## Reading RNA VAF vs DNA VAF

RNA VAF ≠ DNA VAF is the SIGNAL, not noise: allelic imbalance, NMD, and
expression level all shift it. Treat the deviation as the measured object
(“变异的转录效应”), not as a quality problem to correct away.

## Effect-type checklist (each maps to a thesis claim)

1. Mutant allele expression: fraction of A-tier variants with alt reads in
   RNA + RNA VAF distribution.
2. RNA/DNA VAF ratio distribution (~1 → biallelic expression; <1 →
   silencing/NMD); group-level shift = “same variants read out
   differently”.  
3. ASE: WASP-corrected mapping, beta-binomial test, group comparison.
4. NMD: stopgain/frameshift genes downregulated. Verify the annotation
   first — a frameshift_count=0 in a burden table may be a counting-scope
   artifact, not biology.
5. CNV–expression dosage consistency within called segments (dosage
   buffering is part of “解读稳定”).
6. Variant-gene vs non-variant-gene expression levels.

## pVAC-Seq / pVACtools fit note

Input shape matches (somatic VCF + RNA-seq expression/read support), and
mouse is technically feasible: E14 = 129P2/OlaHsd, H-2b (class I
H-2Kb/H-2Db via NetMHCpan; class II I-Ab via NetMHCIIpan; pVACtools v7
handles non-human alleles). But its OUTPUT — MHC-presented mutant peptides
— is translation/immune-layer evidence, and in-vitro mESC/totipotent-like
 cultures lack immune surveillance while totipotent cells express low
MHC-I, so “neoantigen” framing has no footing. Use only for a
safety/immunogenicity/tumorigenicity appendix, worded as 潜在突变多肽呈递
潜能; otherwise record “translation/immune presentation potential not
assessed” as a limitation. Never cite it as transcriptional evidence.
