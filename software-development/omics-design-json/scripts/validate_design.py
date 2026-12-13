#!/usr/bin/env python3
"""Validate an Omics design JSON against its meta TSV with the real parser.

Usage: validate_design.py <meta.tsv> <design.json> [--repo DIR] [--workflow NAME]

Runs MetadataUtils with the design, prints the derived group_pairs and
designPairs (control_vs_experiment), and fails on any validation error.
Fastq staging is stubbed: multi-lane merges are GB-scale and irrelevant
to design validation.
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("meta")
p.add_argument("design")
p.add_argument("--repo", default="/data/16T/luosg/workflow/Omics")
p.add_argument("--workflow", default=None)
args = p.parse_args()

sys.path.insert(0, str(Path(args.repo) / "src" / "common" / "util"))
from MetaUtil import MetadataUtils


def _fast_merge(self, files, out):
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_bytes(b"placeholder")


MetadataUtils._merge_files = _fast_merge

design = json.load(open(args.design))
mu = MetadataUtils(
    outdir=tempfile.mkdtemp(prefix="design_validate_"),
    meta=args.meta,
    workflow=args.workflow,
    design=design,
)
samples, sample_pairs, group_pairs, *_ = mu.run()

for gp in group_pairs:
    print(f"{gp.ctr_group_name}_vs_{gp.exp_group_name}")
    print(f"  ctr({gp.ctr_group_name}): {gp.ctr_sample_ids}")
    print(f"  exp({gp.exp_group_name}): {gp.exp_sample_ids}")
print(f"group_pairs: {len(group_pairs)}, designPairs: {len(sample_pairs)}")
for dp in sample_pairs:
    print(f"  pair {dp.ctr_sample_id} vs {dp.exp_sample_id}")
print("VALIDATION OK")
