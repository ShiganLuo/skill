# Plotting-module verification with synthetic fixtures

How to verify a genomic-track/figure module engine (regionplot, deeptools,
te_locus_coverage, ...) end-to-end when the host python lacks the deps:
run everything inside the module's registered SIF.

## Run the engine and parser tests in the module SIF

The SIF path is the `env` map entry the module's yaml/def registers
(e.g. `/data/16T/Database/env/regionplot/regionplot.sif`).

    # parser unit tests: import the engine module directly
    cp modules/<mod>/bin/<engine>.py $SCRATCH/
    apptainer exec <sif> python - <<'EOF'
    import sys; sys.path.insert(0, "<scratch>")
    from <engine> import parse_regions   # assert exact tuples
    EOF

    # full render: synthetic tracks + group map + regions file
    apptainer exec <sif> python <engine>.py -r regions.txt -t tracks.tsv \
        -g group_map.tsv -o out --formats png svg -l run.log

Assert exit 0 AND every declared output file exists, then vision-check one
PNG: expected track count, labels `{sample_id} ({group})`, distinct group
colors, signal where the fixture put it.

## Statistics-figure verification with the vendored house scripts

The same SIF discipline applies to significance-figure engines
(sigtest-style per-feature renderers). Copy the module's WHOLE bin/
(the engine plus its vendored house scripts — statistical_test.py /
bar_significance.py / boxplot.py import each other's directory) into
scratch, bind the repo if the engine lives there, and run with a small
long-table fixture including (a) a clearly separated feature (expect
stars + p), (b) an overlapping one (expect ns), and (c) a too-few-points
feature (expect skip, no figure, no crash — a render pool that re-tests
instead of consuming the results table dies here and takes the batch
with it). Vision-check one significant PNG for the house-boxplot five:
distribution (box + jitter), stars + p-value bracket, effect size +
interpretation top-right, test name bottom-left, Mean/SD per group.
A seaborn import failure means the module's SIF lacks it — probe the SIF
before wiring (sv.sif has seaborn, fiberseq.sif does not).

## Synthetic bigWig fixture (pyBigWig, inside the SIF)

Only the span/step call form works; passing per-entry `ends=` lists raises
"You must provide a valid set of entries":

    import pyBigWig
    bw = pyBigWig.open("WT.bw", "w")
    bw.addHeader([("chr1", 195471971)])  # chrom sizes: assests/test/data/ref/chrom.sizes
    starts = list(range(5000000, 5020000, 10))
    values = [round(max(0.0, 1.0 - abs(p - 5010000) / 8000.0) * scale, 3)
              for p in starts]
    bw.addEntries("chr1", starts, values=values, span=10, step=10)
    bw.close()

Two samples with different `scale` (10 vs 4) over one triangular peak
make the tracks visually distinguishable per sample.

## Region-string coordinate semantics (pyGenomeTracks)

`--region chrom:start-end` coordinates are passed verbatim to the bigWig
fetch: a list row `chrom:start-end` plots the SAME 0-based half-open
window as a BED row `chrom start end`. Between the two input formats of
a regions file there is NO ±1 conversion — parse once, forward verbatim.
