# Event-table x region-class annotator with genomic-background enrichment.
# See sv-genomic-context-annotation SKILL.md for definitions and pitfalls.
# Usage:
#   python annotate_variant_sites.py --events mei_events.tsv --gtf ref.gtf \
#     --telocen telocen.bed --fai ref.fa.fai --outdir ins_site_annotation
import argparse, csv, os
from bisect import bisect_right
from collections import defaultdict


def load_promoters(gtf, up, down):
    """transcript TSS (start on +, end on -) -> merged windows with gene sets."""
    ivs = defaultdict(list)
    for line in open(gtf):
        if line.startswith("#"):
            continue
        f = line.rstrip("\n").split("\t")
        if len(f) < 9 or f[2] != "transcript":
            continue
        tss = int(f[3]) if f[6] == "+" else int(f[4])
        gene = ""
        for a in f[8].split(";"):
            a = a.strip()
            if a.startswith('gene "') or a.startswith('gene_id "'):
                gene = a.split('"')[1]
                break
        ivs[f[0]].append((max(1, tss - up), tss + down, gene))
    merged = {}
    for chrom, lst in ivs.items():
        lst.sort()
        blocks = []
        for s, e, g in lst:
            if blocks and s <= blocks[-1][1]:
                blocks[-1][1] = max(blocks[-1][1], e)
                blocks[-1][2].add(g)
            else:
                blocks.append([s, e, {g}])
        merged[chrom] = ([b[0] for b in blocks], [b[1] for b in blocks], [b[2] for b in blocks])
    return merged


def prom_hit(merged, chrom, pos):
    if chrom not in merged:
        return None
    starts, ends, genes = merged[chrom]
    i = bisect_right(starts, pos) - 1
    return genes[i] if i >= 0 and pos <= ends[i] else None


def load_telocen(bed):
    tc = defaultdict(list)
    for line in open(bed):
        f = line.split("\t")
        tc[f[0]].append((int(f[1]), int(f[2]), f[3].strip()))
    return tc


def tc_class(tc, chrom, pos):
    for s, e, c in tc.get(chrom, []):
        if s < pos <= e:
            return c
    return "none"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--events", required=True, help="event TSV with chrom/pos/id/group/family cols")
    p.add_argument("--gtf", required=True)
    p.add_argument("--telocen", required=True, help="reference-coordinate telocen BED")
    p.add_argument("--fai", required=True)
    p.add_argument("--outdir", required=True)
    p.add_argument("--prom-up", type=int, default=2000)
    p.add_argument("--prom-down", type=int, default=500)
    p.add_argument("--chrom-col", default="chrom")
    p.add_argument("--pos-col", default="pos")
    p.add_argument("--group-col", default="group")
    p.add_argument("--family-col", default="family")
    args = p.parse_args()
    os.makedirs(args.outdir, exist_ok=True)

    prom = load_promoters(args.gtf, args.prom_up, args.prom_down)
    tc = load_telocen(args.telocen)

    genome_bp = 0
    for line in open(args.fai):
        genome_bp += int(line.split("\t")[1])
    prom_bp = sum(e - s for c in prom for s, e in zip(prom[c][0], prom[c][1]))
    tc_bp = defaultdict(int)
    for chrom, ivs in tc.items():
        for s, e, c in ivs:
            tc_bp[c] += e - s

    rows = list(csv.DictReader(open(args.events), delimiter="\t"))
    classes = sorted({c for ivs in tc.values() for _, _, c in ivs}) + ["none"]
    classes = list(dict.fromkeys(classes))
    groups = sorted({r[args.group_col] for r in rows})
    summary = defaultdict(int)
    fam_summary = defaultdict(int)
    prom_genes = defaultdict(lambda: defaultdict(int))
    prom_rows = []

    with open(f"{args.outdir}/variant_site_annotation.tsv", "w", newline="") as out:
        w = csv.writer(out, delimiter="\t")
        w.writerow([args.chrom_col, args.pos_col, "id", args.group_col, args.family_col,
                    "telocen_class", "in_promoter", "promoter_genes"])
        for r in rows:
            chrom, pos = r[args.chrom_col], int(r[args.pos_col])
            cls = tc_class(tc, chrom, pos)
            pg = prom_hit(prom, chrom, pos)
            genes_str = ";".join(sorted(pg)) if pg else ""
            w.writerow([chrom, pos, r.get("id", ""), r[args.group_col], r[args.family_col],
                        cls, "yes" if pg else "no", genes_str])
            summary[(r[args.group_col], cls)] += 1
            fam_summary[(r[args.family_col], cls)] += 1
            if pg:
                label = r.get("gene", "") or sorted(pg)[0]
                prom_genes[label][r[args.group_col]] += 1
                prom_rows.append((chrom, pos, r.get("id", ""), r[args.group_col],
                                  r[args.family_col], r.get("ins_len", ""), r.get("context", ""),
                                  r.get("gene", ""), genes_str, cls, r.get("full_length_L1", "")))

    with open(f"{args.outdir}/variant_site_summary.tsv", "w") as f:
        f.write("group\t" + "\t".join(classes) + "\tpromoter\ttotal\n")
        for g in groups + ["ALL"]:
            gg = groups if g == "ALL" else [g]
            tot = sum(summary[(x, c)] for x in gg for c in classes)
            n_prom = sum(1 for r in prom_rows if g == "ALL" or r[3] == g)
            f.write(g + "\t" + "\t".join(str(sum(summary[(x, c)] for x in gg)) for c in classes)
                    + "\t" + str(n_prom) + "\t" + str(tot) + "\n")

    fam_prom = defaultdict(int)
    for r in prom_rows:
        fam_prom[r[4]] += 1
    with open(f"{args.outdir}/variant_site_family_summary.tsv", "w") as f:
        f.write("family\t" + "\t".join(classes) + "\tpromoter\n")
        for fam in sorted({k[0] for k in fam_summary}):
            f.write(fam + "\t" + "\t".join(str(fam_summary[(fam, c)]) for c in classes)
                    + "\t" + str(fam_prom.get(fam, 0)) + "\n")

    fl = {r[7] for r in prom_rows if r[10] == "True"}
    with open(f"{args.outdir}/promoter_genes.tsv", "w") as f:
        cols = "\t".join(groups)
        f.write(f"gene\t{cols}\ttotal\tfull_length_L1\n")
        for g, d in sorted(prom_genes.items(), key=lambda kv: -sum(kv[1].values())):
            f.write(g + "\t" + "\t".join(str(d.get(x, 0)) for x in groups)
                    + "\t" + str(sum(d.values())) + "\t" + str(g in fl) + "\n")

    with open(f"{args.outdir}/promoter_events.tsv", "w") as f:
        f.write("chrom\tpos\tid\tgroup\tfamily\tins_len\tcontext\tpipeline_gene\t"
                "promoter_genes\ttelocen_class\tfull_length_L1\n")
        for r in sorted(prom_rows, key=lambda x: (x[0], x[1])):
            f.write("\t".join(str(x) for x in r) + "\n")

    n = len(rows)
    n_prom = len(prom_rows)
    with open(f"{args.outdir}/enrichment.tsv", "w") as f:
        f.write("class\tevents\tpct_events\tpct_genome_bp\tfold\n")
        for label, k, bp in [("promoter", n_prom, prom_bp)] + [
                (c, sum(summary[(g, c)] for g in groups), tc_bp[c]) for c in classes if c != "none"]:
            gf = bp / genome_bp
            exp = n * gf
            f.write(f"{label}\t{k}\t{k/n*100:.3f}\t{gf*100:.3f}\t{k/exp:.2f}\n" if exp else f"{label}\t{k}\t0\t0\tNA\n")
    with open(f"{args.outdir}/background.txt", "w") as f:
        f.write(f"genome_bp\t{genome_bp}\n")
        f.write(f"promoter_bp(-{args.prom_up}/+{args.prom_down})\t{prom_bp}\t{prom_bp/genome_bp*100:.3f}%\n")
        for c in classes:
            if c != "none":
                f.write(f"{c}_bp\t{tc_bp[c]}\t{tc_bp[c]/genome_bp*100:.3f}%\n")
        f.write(f"events_total\t{n}\n")
    print(f"events={n} promoter_hits={n_prom} -> {args.outdir}")


if __name__ == "__main__":
    main()
