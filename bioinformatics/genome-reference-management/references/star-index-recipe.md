# STAR genome index build recipe

Replicates `modules/star/star.smk`'s `star_index` rule so shared Database indexes
match what the workflow would build.

## Command

```bash
apptainer exec -B /data:/data /data/16T/Database/env/star/star.sif STAR \
  --runMode genomeGenerate --runThreadN 16 \
  --genomeDir <fasta_dir>/star --genomeFastaFiles <fasta> \
  --genomeSAindexNbases <auto> --sjdbGTFfile <gtf> --sjdbOverhang 100 \
  --limitGenomeGenerateRAM 64000000000 --outTmpDir <fasta_dir>/star_tmp
```

- Output dir is ALWAYS `<fasta_dir>/star` (sibling of the FASTA) — the convention
  configs expect for `genome.references.<build>.star_index_dir`.
- The SIF (`/data/16T/Database/env/star/star.sif`, STAR 2.7.11b) is what the
  workflow resolves via `sif()` in `modules/common/common.smk` from the config `env`
  section; `-B /data:/data` is required for apptainer to see the Database.
- `--sjdbOverhang 100` is the default (`Params.star.index.sjdbOverhang`).
- `--sjdbGTFfile`: the build's annotation GTF in the same dir (e.g. GENCODE
  `gencode.vM38...gtf`, NCBI `*_genomic.gtf`, ENSEMBL `*.gtf`).
- `--limitGenomeGenerateRAM`: raise to 64 GB on this 1 TB-RAM host; STAR's 31 GB
  default is tight for human+GTF.
- `--genomeSAindexNbases` auto formula (same as the rule):
  `max(2, min(14, int(log2(G)/2) - 1))`, G = sum of `.fai` lengths — mammalian
  genomes get 14. A wrapper script computes it from the `.fai`:
  `awk '{s+=$2} END {n=int(log(s)/log(2)/2)-1; if(n>14)n=14; if(n<2)n=2; print n}' <fa>.fai`
- Clean up `star_tmp` after success (STAR removes it itself on success — rmtree
  defensively before each run instead).

## Output layout

Complete index contains: `Genome`, `SA`, `SAindex`, `chrName.txt`, `chrLength.txt`,
`chrNameLength.txt`, `chrStart.txt`, `exonInfo.tab`, `exonGeTrInfo.tab`,
`geneInfo.tab`, `transcriptInfo.tab`, `sjdbInfo.txt`, `sjdbList.fromGTF.out.tab`,
`sjdbList.out.tab`, `genomeParameters.txt`, `Log.out`.

## Parallel-build wrapper pattern

```bash
build() {  # name fasta gtf
  ...STAR cmd >> "$logdir/$name.log" 2>&1 && echo -e "OK\t$name\t$idx" >> "$STATUS" \
    || echo -e "FAIL\t$name\t$log" >> "$STATUS"
}
build GRCm38 ... &
build Mmul_10 ... &
wait
```

Run as ONE background process with completion notification; fill configs while it
runs (paths are deterministic), verify index completeness after. Per-build OK/FAIL
status lines are the verification source — the wrapper's exit code alone cannot
tell which genome failed.
