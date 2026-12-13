#!/usr/bin/env python3
"""Probe whether a snakemake named-resource budget actually binds concurrency.

Runs N independent sleep jobs that each declare `weight` of the resource
`--resource-name` under `--resources <resource-name>=<budget>`, measures the
maximum number of concurrently running jobs, and compares it with the
expected min(N, budget//weight). Then repeats with a deliberately MISMATCHED
pool name to confirm the constraint silently stops binding (the regression
test for the name-pairing trap).

Usage:
  resource_packing_probe.py [--snakemake SNAKEMAKE] --weight 56 --budget 120 \
      [--jobs 4] [--cores 4] [--resource-name io_bandwidth_mb_s] \
      [--floor 1] [--sleep 5] [--workdir DIR] [--skip-mismatched]

Exit 0 iff the matched arm hits exactly the expected concurrency and the
mismatched arm (unless skipped) runs all jobs unbounded.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile

SNAKEFILE = '''
rule all:
    input: expand("o{i}.txt", i=range(__JOBS__))

rule probe:
    output: "o{i}.txt"
    resources: __RES__=__WEIGHT__
    shell:
        """echo "$(date +%s.%N) start {wildcards.i}" >> events.tsv
sleep __SLEEP__
echo "$(date +%s.%N) end {wildcards.i}" >> events.tsv
touch {output}"""
'''


def run_arm(snakemake, arm_dir, args, pool_name):
    os.makedirs(arm_dir, exist_ok=True)
    snakefile = os.path.join(arm_dir, "Snakefile")
    with open(snakefile, "w") as fh:
        fh.write(
            SNAKEFILE.replace("__JOBS__", str(args.jobs))
            .replace("__RES__", args.resource_name)
            .replace("__WEIGHT__", str(args.weight))
            .replace("__SLEEP__", str(args.sleep))
        )
    cmd = [
        snakemake, "-s", snakefile, "--directory", arm_dir,
        "--cores", str(args.cores), "--rerun-triggers", "mtime",
        "--resources", "%s=%d" % (pool_name, args.budget),
        "--default-resources", "%s=%d" % (args.resource_name, args.floor),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    events = []
    with open(os.path.join(arm_dir, "events.tsv")) as fh:
        for line in fh:
            parts = line.split()
            if len(parts) == 3:
                events.append((float(parts[0]), parts[1]))
    events.sort()
    cur = peak = 0
    for _, what in events:
        cur += 1 if what == "start" else -1
        peak = max(peak, cur)
    return peak, proc.returncode, proc.stderr[-400:]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--snakemake", default="snakemake")
    p.add_argument("--resource-name", default="io_bandwidth_mb_s")
    p.add_argument("--weight", type=int, required=True,
                   help="per-job resource demand (must be <= budget)")
    p.add_argument("--budget", type=int, required=True)
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--cores", type=int, default=4)
    p.add_argument("--floor", type=int, default=1)
    p.add_argument("--sleep", type=int, default=5)
    p.add_argument("--workdir", default=None)
    p.add_argument("--skip-mismatched", action="store_true")
    args = p.parse_args()

    if args.weight > args.budget:
        sys.exit("weight must be <= budget (weight > budget never schedules)")
    root = args.workdir or tempfile.mkdtemp(prefix="res_probe_")
    os.makedirs(root, exist_ok=True)

    expected = min(args.jobs, args.budget // args.weight)
    ok = True

    peak, rc, err = run_arm(args.snakemake, os.path.join(root, "matched"),
                            args, args.resource_name)
    print("matched pool %s=%d: max_concurrent=%d expected=%d rc=%d" %
          (args.resource_name, args.budget, peak, expected, rc))
    if peak != expected or rc != 0:
        ok = False
        print("  FAIL: %s" % err.strip())

    if not args.skip_mismatched:
        peak_m, rc_m, err_m = run_arm(
            args.snakemake, os.path.join(root, "mismatched"), args,
            "__unconsumed_budget")
        print("mismatched pool __unconsumed_budget=%d: max_concurrent=%d "
              "expected=%d (unbounded) rc=%d" %
              (args.budget, peak_m, args.jobs, rc_m))
        if peak_m != args.jobs or rc_m != 0:
            ok = False
            print("  FAIL: %s" % err_m.strip())
        if peak_m == expected and args.jobs > expected:
            print("  NOTE: matched and mismatched arms identical -> names "
                  "still not paired")

    print("RESULT: %s" % ("PASS" if ok else "FAIL"))
    if not args.workdir:
        shutil.rmtree(root, ignore_errors=True)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
