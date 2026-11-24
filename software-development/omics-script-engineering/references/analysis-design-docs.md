# Analysis Design Documents (写作构思 / 分析设计)

When the deliverable is a design document for an analysis or
classification and the user reviews it (a draft they reject as 天真 or
不清晰 is this signal), the doc is ENGINEERING-shaped, layered so each
layer references only the one above:

1. **Data objects at file level.** The exact input files per sample
   (paths/patterns from existing runs) and the record object (join key)
   that ties them — e.g. (sample, chrom, pos, ref, alt) joining a somatic
   VCF to an RNA VCF and a pileup table. 对象 means THESE files and their
   columns, never an abstract entity ("a mutation"); a doc that never
   names the BAM/VCF behind each criterion does not read as a design to
   this user.
2. **Metric dictionary with provenance.** One line per metric, tagged
   [S] software-product column (name the VCF field AND which sample
   column), [B] computed from a BAM at run time (tool + filter params),
   [D] derived (formula). Also list metrics deliberately NOT reused and
   why (already consumed upstream).
3. **Decision logic as an ordered state machine** over those metrics —
   explicit states, precedence with a one-clause mechanism each (artifact
   rejection BEFORE numeric tiers: artifacts score HIGH on the numerics,
   so numeric-first evaluation launders them), and the complete label
   space including the "cannot exist" cells and why.
4. **Statistics on aggregated labels only.** Name the compared
   aggregates and what each denominator excludes (no-information and
   rejected classes stay out).

**Method-choice gate.** Adopt a correction/filtering method only when
its effect size is comparable to the thresholds it could move, and apply
it symmetrically to both sides of any compared ratio — a precision
method bolted onto a coarse-threshold path is over-engineering, and a
one-sided correction introduces the very bias it claims to remove.
Record known biases left uncorrected as limitations with the reason, not
as methods.

**Reference implementations.** When the user names a reference
implementation (参照 X), decode ITS rules from source first — label
semantics, thresholds, precedence, what each branch actually checks —
then document inheritance and every deliberate deviation with its
reason; a deviation without a stated reason reads as a misreading of
the reference.
