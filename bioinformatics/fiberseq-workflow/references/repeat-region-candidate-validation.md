# Repeat-region candidate validation (coverage gaps / satellite-array polymorphism)

Candidate structural findings defined by coverage/alignment behavior in low-
mappability regions — telomere/centromere zero-coverage gaps, satellite-array
length or copy-number candidates, "sample-specific" uncovered segments. Use
this checklist before any wording beyond 候选, and before answering "这能作为
科学支持吗" with anything other than a tiered verdict.

## Evidence-status rules (always on)

- A finding defined by zero coverage in repeats is a candidate by default:
  mapping failure explains everything a coverage gap shows. Only evidence that
  mapping failure cannot explain (junction reads, breakpoint clips with unique
  flank anchors) upgrades it.
- Never cite repeat-overlap of a coverage-defined finding as independent
  support — the finding is defined where reads fail to map, which is where the
  repeats are, so the overlap is partly definitional (circular). The load-bearing
  evidence is the sample-specific-vs-shared differential plus read-level checks.
- n=1 per group caps wording at 个体间多态 / 组水平趋势. Function or phenotype
  links ("影响着丝粒功能或衰老表型") remain open questions for discussion
  until multi-individual validation exists.
- Deliverable tier per finding (read_supported / clip_supported /
  coverage_pattern_only / unsupported); conclusions only from the top two
  tiers, coverage-pattern-only stays resource-level (候选图谱).

## Evidence-upgrade axes (each kills one alternative explanation)

1. **Depth-matched rescan** — zero-coverage run counts scale with sequencing
   depth: the shallower sample manufactures "specific" gaps. Downsample the
   deeper sample to the shallower one's window depth (deterministic keep:
   md5(read.query_name) first 8 bytes → uniform [0,1); hash the NAME not the
   record, so primary + supplementary of one molecule stay together), re-run
   the scan, and report how many specific gaps persist vs become shared.
2. **Read-level junction confirmation** — per gap: full-gap-spanning junction
   reads (M blocks both sides, D/N covering most of the gap), partial junction
   reads at either boundary (D/N ≥ 1 kb crossing), soft-clipped reads piled at
   boundaries. Tier: ≥2 independent MAPQ≥20 junction reads = read-supported;
   ≥2 clip reads = clip-supported. Main callers (pbsv etc.) missing the event
   is EXPECTED for repeat length variants — neither support nor refutation.
3. **Orthogonal depth-derived CN** — relCN = mean M depth over the repeat span /
   mean depth over non-repeat flank (≤100 kb each side, repeat-masked); oriented
   ratio relCN(gap sample)/relCN(other) across gap-hit arrays with sign test;
   non-hit arrays in the same windows as background spread.
4. **Mappability audit** — per interval per sample: MAPQ spectrum (frac 0,
   <20, ≥20), supplementary/secondary fraction, alignment length, per-bin
   coverage CV. Repeat-locus signals at MAPQ ~1 with no flank anchoring are
   indistinguishable from multi-mapping artifacts.

## Reproduce-baseline self-check gate

Before extending a scan whose results already exist as a table: reimplement the
producing scan and require exact reproduction of every baseline row
(coordinate-level) before running any new variant; print missing/extra lists
verbatim instead of silently tolerating mismatches. The self-check doubles as
the 口径 record (window size, minimum run length, the "internal = covered both
sides" rule, M-block coverage semantics) — record the mode that matched (e.g.
supplementary included vs primary-only) and use it for all new scans.

## BAM recipes

- Coverage from cigartuples: count M/=/X blocks; D/N advance the reference
  without coverage. `get_blocks()` splits on D too (fine for coverage), but
  junction classification needs an explicit cigartuples walk.
- Internal zero-run scan: maximal zero-coverage runs ≥ min length, excluding
  runs touching the scan-window edges ("两端均有覆盖").
- pysam on pipeline BAMs named `x.sorted.bam` with index `x.sorted.bai`: pass
  `index_filename=` explicitly — auto-detection reliably finds only `x.bam.bai`.
- 400+ GB BAMs: fetch per window, stream reads, per-window np.int32 coverage
  arrays (MB-scale); never fetch whole chromosomes, keep RAM < 2 GB.

## Pro/flash split for the runs

Pro writes the scripts (definitions, tier logic, test orientation are
"wrong-but-plausible" territory) and smoke-tests one input slice; flash runs
the full passes and reports verbatim summary lines + output row counts against
pre-stated baselines (shared SPEC.md for parallel runners: interpreter line,
read-only discipline, time boxes, stop-loss). Pro interprets tiers and wording.
