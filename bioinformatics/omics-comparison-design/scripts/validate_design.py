#!/usr/bin/env python3
"""Validate an Omics design JSON against the real meta via MetaUtil.

Runs MetadataUtils.run() (the same build_design_model_pairs path as
run.py --design) and prints the derived group_pairs / designPairs.
Multi-lane fastq merging is stubbed out (validation does not need merged
reads and the real merge is minutes of I/O per multi-lane sample).

Usage:
  python3 validate_design.py --meta meta.tsv --design design.json \
      --workflow scRNAseq [--outdir /tmp/design_validate]
"""
import argparse
import json
import os
import sys

OMICS_UTIL = "/data/16T/luosg/workflow/Omics/src/common/util"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--meta", required=True)
    p.add_argument("--design", required=True)
    p.add_argument("--workflow", default="scRNAseq")
    p.add_argument("--outdir", default="/tmp/design_validate")
    args = p.parse_args()

    sys.path.insert(0, OMICS_UTIL)
    from MetaUtil import MetadataUtils

    def _fast_merge(self, files, out):
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "wb") as fh:
            fh.write(b"placeholder")

    MetadataUtils._merge_files = _fast_merge

    with open(args.design, encoding="utf-8") as fh:
        design = json.load(fh)

    mu = MetadataUtils(outdir=os.path.abspath(args.outdir),
                       meta=os.path.abspath(args.meta),
                       workflow=args.workflow, design=design)
    samples, sample_pairs, group_pairs, *_ = mu.run()

    print("=== samples ===")
    for k, v in samples.items():
        print(f"  {k}\ttissue={getattr(v, 'tissue', None)}"
              f"\tgroup={getattr(v, 'group', None)}")
    print(f"\n=== group_pairs ({len(group_pairs)}) ===")
    for gp in group_pairs:
        print(f"  {gp.ctr_group_name}_vs_{gp.exp_group_name}")
        print(f"    ctr = {gp.ctr_sample_ids}")
        print(f"    exp = {gp.exp_sample_ids}")
    print(f"\n=== designPairs ({len(sample_pairs)}) ===")
    for dp in sample_pairs:
        print(f"  {dp.ctr_sample_id} vs {dp.exp_sample_id}")
    print("\nVALIDATION OK")


if __name__ == "__main__":
    main()
