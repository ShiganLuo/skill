# Mod-density metric verification (depth normalization)

The region-class engines' mark-density metrics are computed WITHOUT coverage
normalization: `mcpg` (censat_profile.py) = marks / region-kb,
`m6a_per_fiber` (quant_matrix.py) = marks per covering fiber (also
fiber-span sensitive). Both scale with how many bases each sample actually
has aligned in the region — a structural gap or depth imbalance in one
sample inflates the other side's "difference". Verify before claiming:

## Per-aligned-base density recipe (pysam, fiberseq SIF)

```python
import pysam
# mm_positions lives in modules/fiberbrowser/bin/fiberbrowser.py
for r in af.fetch(chrom, s, e):
    if r.is_unmapped or r.is_secondary or r.is_supplementary: continue
    nfib += 1
    # read->ref map via CIGAR
    ref_of_read = {}; ref, read = r.reference_start, 0
    for op, ln in (r.cigartuples or []):
        if op in (0, 7, 8):
            for i in range(ln): ref_of_read[read + i] = ref + i
            read += ln; ref += ln
        elif op in (2, 3): ref += ln
        else: read += ln
    # aligned bases: CLAMP every block to the region
    for a, b in r.get_blocks():
        aln += max(0, min(b, e) - max(a, s))
    # marks via MM tag: CpG = C+/G-, m6A = A+/A-
    for part in str(r.get_tag('MM')).split(';'):
        if part[:2] in ('C+', 'G-', 'A+', 'A-'):
            for p in mm_positions(part, r.query_sequence):
                x = ref_of_read.get(p)
                if x is not None and s <= x < e: marks += 1
# report marks per aligned Mb + fiber-count ratio (aged/youth)
```

## Decision rule

- Compare the raw metric ratio to the per-aligned-base ratio and the
  fiber-count ratio. Raw ratio tracking the fiber-count ratio while the
  per-base ratio is ~1.0 = depth artifact, not biology.
- Report per-aligned-base densities (and fiber counts) alongside any raw
  engine metric in result tables; conclusions cite the normalized number.
- The same normalization applies to any hand-summarized mark count from
  long tables (m6a_per_fiber_long, te_cpg_long): divide by covered bases,
  not by region count.

## Pitfalls

- **Clamp get_blocks() intervals to the query region**: `min(b,e)-max(a,s)`
  goes NEGATIVE for blocks lying outside the window and silently corrupts
  the density denominator; use `max(0, min(b,e)-max(a,s))`.
- Vision-reading a fiberbrowser figure cannot establish methylation-density
  differences — per-track spike density tracks fiber count visually too;
  only the computed per-base numbers decide.
- Mod channels carry project-level caveats (see SKILL.md: on this user's
  macaque data m6A is a fibertools prediction) — normalize first, then
  apply the channel caveat to the interpretation.
