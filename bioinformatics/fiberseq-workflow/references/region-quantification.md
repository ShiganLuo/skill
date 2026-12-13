# Region-level quantification over custom BED sets

Quantify per-region modification / accessibility from `ft extract` bed12
outputs without rerunning per-read steps. Per-sample inputs live at
`common/4_elements/{sample}/{sample}.{m6a,nuc,msp,fire}.bed.gz`
(`ft extract -r` deliverables).

## quant_matrix.py — per-region matrix

    python modules/fiberseq/bin/quant_matrix.py run \
      -p regions.bed \
      -s {s}.msp.bed.gz -u {s}.nuc.bed.gz \
      -a {s}.m6a.bed.gz -f {s}.fire.bed.gz \
      -o OUT/{tag}/{s} --sample {s} -l LOG/quant_{tag}_{s}.log

One call per (region set, sample). Writes
`OUT/{tag}/{s}/{s}.region_quant.tsv` (columns include fire_frac,
percent_accessible, nuc_occupancy per region).

## te_modification.py — per-fiber mark density, cross-sample

    python modules/fiberseq/mods/bin/te_modification.py \
      --mods S1:S1.m6a.bed.gz,S2:S2.m6a.bed.gz \
      --msp S1.msp.bed.gz,S2.msp.bed.gz \
      --te regions.bed \
      --group-samples '{"groupA":["S1"],"groupB":["S2"]}' \
      --mod-type m6a --min-fibers 3 \
      --out-long OUT_long.tsv --out-loci OUT_loci.tsv \
      --tmp-dir TMP -l LOG.log

- `--mod-type` selects the mark (m6a or cpg) and must match the beds
  passed to `--mods`; `--msp` is required alongside (MSP context).
- `--out-loci`: wide per-locus table (`{sample}.{mod}_per_fiber`,
  `{sample}.fibers`); `--out-long`: stacked long form.
- `--group-samples` is a JSON group→samples map; with n=1 per group the
  output supports region-level consistency tests only, never sample-level
  significance.
- `--min-fibers 3` is the coverage floor used in analysis READMEs.
