#!/usr/bin/env python3
"""cross_cell engine acceptance harness (receipt-replay method).

For every product=figure combo of a (re)built cross_cell_index.tsv, replay
the tree's receipt .sh python line with -o redirected into scratch, run the
real engine, and classify:

  REGRESSION_OK  old TSV carried stats and the new TSV is cell-identical
                 (unchanged combos must not move)
  POPULATED      old TSV was empty/missing and the new one carries stats
                 (the victims of an engine name-resolution fix)
  NEW_ONLY       no old TSV to compare, new one carries stats
  failures: NO_RECEIPT / BAD_RECEIPT / TIMEOUT / EXIT_n / DRAWN_LT2 /
            TSV_CHANGED / STILL_EMPTY

Optionally diff --old-index vs --new-index: combos flipping figure ->
skipped are stale products snakemake will never clean; their dirs join the
cleanup manifest (category figure_to_skipped) beside the POPULATED dirs
(category empty_victim_regen) which must be deleted before the rerun
regenerates them.

Usage:
    python scripts/cross_cell_engine_harness.py \
        --new-index <rebuilt cross_cell_index.tsv> \
        [--old-index <previous cross_cell_index.tsv>] \
        --tree <...>/function/go_kegg \
        --scratch <workdir> \
        [--python /home/luosg/miniforge3/bin/python] [--min-drawn 2]

Outputs in --scratch: validation_results.tsv, cleanup_manifest.tsv.
Exit 0 only when every combo classifies REGRESSION_OK / POPULATED /
NEW_ONLY.
"""
import argparse
import csv
import glob
import os
import re
import shlex
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

ENVVARS = {"OMP_NUM_THREADS": "2", "OPENBLAS_NUM_THREADS": "2",
           "MKL_NUM_THREADS": "2", "NUMBA_NUM_THREADS": "2",
           "VECLIB_MAXIMUM_THREADS": "2"}
OK_CLASSES = ("REGRESSION_OK", "POPULATED", "NEW_ONLY")


def path_set(name: str) -> str:
    """Same filesystem token as the .smk path_set(): keep all 7 copies in sync."""
    return (str(name).replace(" ", "_").replace("/", "_").replace(",", "_")
            .replace("'", "").replace('"', ""))


def load_tsv(path):
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def has_stats(rows):
    return any(r.get("gsea_NES") or r.get("ora_up_padj")
               or r.get("ora_down_padj") for r in rows)


def parse_args(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--new-index", required=True)
    p.add_argument("--old-index", default="")
    p.add_argument("--tree", required=True,
                   help="the go_kegg root of the real tree")
    p.add_argument("--scratch", required=True)
    p.add_argument("--python", default="/home/luosg/miniforge3/bin/python")
    p.add_argument("--min-drawn", type=int, default=2,
                   help="decide_product display gate (>= 2 ORA-significant "
                        "cells); keep in sync with discover_cross_cell")
    p.add_argument("--jobs", type=int, default=8)
    return p.parse_args(argv)


def replay_receipt(combo_dir, outdir, python_bin):
    """argv of the production engine invocation, -o redirected to outdir."""
    receipts = glob.glob(os.path.join(combo_dir, "*.sh"))
    if not receipts:
        return None, "NO_RECEIPT"
    text = open(receipts[0]).read()
    py_lines = [ln for ln in text.splitlines()
                if ln.lstrip().startswith("python ")]
    if len(py_lines) != 1:
        return None, f"BAD_RECEIPT({len(py_lines)} python lines)"
    argv = shlex.split(py_lines[0])
    for flag in ("-o", "--out"):
        if flag in argv:
            argv[argv.index(flag) + 1] = outdir
            break
    else:
        return None, "BAD_RECEIPT(no -o)"
    argv[0] = python_bin
    return argv, ""


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    tree = os.path.abspath(args.tree)
    runs_dir = os.path.join(args.scratch, "runs")
    os.makedirs(runs_dir, exist_ok=True)

    new_rows = [r for r in load_tsv(args.new_index)
                if r["product"] == "figure" and r["mode"] == "gene"]
    print(f"[harness] figure combos to validate: {len(new_rows)}", flush=True)

    def run_combo(row):
        counter, mode, tissue = row["counter"], row["mode"], row["tissue"]
        contrast, token = row["contrast"], path_set(row["set"])
        combo_dir = os.path.join(tree, counter, mode, tissue, contrast,
                                 "cross_cell", token)
        tag = f"{tissue}/{contrast}/{token}"
        outdir = os.path.join(
            runs_dir, f"{counter}__{mode}__{tissue}__{contrast}__{token}")
        argv, err = replay_receipt(combo_dir, outdir, args.python)
        if argv is None:
            return (tag, err, "")
        os.makedirs(outdir, exist_ok=True)
        env = dict(os.environ)
        env.update(ENVVARS)
        env.pop("PYTHONPATH", None)
        try:
            p = subprocess.run(argv, capture_output=True, text=True,
                               timeout=180, env=env)
        except subprocess.TimeoutExpired:
            return (tag, "TIMEOUT", "")
        if p.returncode != 0:
            return (tag, f"EXIT_{p.returncode}",
                    (p.stdout + p.stderr)[-400:])
        new = load_tsv(os.path.join(outdir, "cross_cell_NES_overview.tsv"))
        n_drawn = sum(1 for r in new if r.get("drawn") == "True")
        if n_drawn < args.min_drawn:
            return (tag, "DRAWN_LT2", f"drawn={n_drawn}")
        old_path = os.path.join(combo_dir, "cross_cell_NES_overview.tsv")
        if not os.path.isfile(old_path):
            cls = "NEW_ONLY" if has_stats(new) else "STILL_EMPTY"
            return (tag, cls, f"drawn={n_drawn}/{len(new)}")
        old = load_tsv(old_path)
        if has_stats(old):
            if old != new:
                return (tag, "TSV_CHANGED",
                        f"old_rows={len(old)} new_rows={len(new)}")
            return (tag, "REGRESSION_OK", f"drawn={n_drawn}/{len(new)}")
        if not has_stats(new):
            return (tag, "STILL_EMPTY", f"drawn={n_drawn}")
        return (tag, "POPULATED", f"drawn={n_drawn}/{len(new)}")

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = list(pool.map(run_combo, new_rows))

    counts = Counter(r[1] for r in results)
    print("[harness] summary:", dict(counts))
    fails = [r for r in results if r[1] not in OK_CLASSES]
    res_path = os.path.join(args.scratch, "validation_results.tsv")
    with open(res_path, "w") as fh:
        fh.write("tag\tclass\tdetail\n")
        for r in results:
            fh.write("\t".join(x or "" for x in r) + "\n")
    print(f"[harness] failures: {len(fails)} -> {res_path}")
    for r in fails[:20]:
        print("  FAIL", r[0], r[1], r[2][:200])

    # cleanup manifest: figure->skipped flips + dirs the rerun must regenerate
    manifest = []
    if args.old_index:
        new_by_key = {(r["counter"], r["mode"], r["tissue"], r["contrast"],
                       r["set"]): r for r in load_tsv(args.new_index)}
        for o in load_tsv(args.old_index):
            if o["product"] != "figure" or o["mode"] != "gene":
                continue
            n = new_by_key.get((o["counter"], o["mode"], o["tissue"],
                                o["contrast"], o["set"]))
            if n is not None and n["product"] != "figure":
                manifest.append(("figure_to_skipped", os.path.join(
                    tree, o["counter"], o["mode"], o["tissue"], o["contrast"],
                    "cross_cell", path_set(o["set"]))))
    regen_tags = {r[0] for r in results if r[1] == "POPULATED"}
    for r in new_rows:
        tag = f"{r['tissue']}/{r['contrast']}/{path_set(r['set'])}"
        if tag in regen_tags:
            manifest.append(("empty_victim_regen", os.path.join(
                tree, r["counter"], r["mode"], r["tissue"], r["contrast"],
                "cross_cell", path_set(r["set"]))))
    prefix = tree + os.sep
    bad = [d for _, d in manifest
           if not d.startswith(prefix)
           or os.path.basename(os.path.dirname(d)) != "cross_cell"]
    if bad:
        print(f"[harness] REFUSING manifest: {len(bad)} paths outside "
              f"<tree>/*/cross_cell/<token>")
        for d in bad[:5]:
            print("  BAD", d)
        return 2
    man_path = os.path.join(args.scratch, "cleanup_manifest.tsv")
    with open(man_path, "w") as fh:
        fh.write("category\tdir\n")
        for cat, d in sorted(manifest):
            fh.write(f"{cat}\t{d}\n")
    print(f"[harness] cleanup manifest: {len(manifest)} dirs -> {man_path}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
