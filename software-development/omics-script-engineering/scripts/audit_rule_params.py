#!/usr/bin/env python3
"""Audit Omics .smk param reads against the 参数精确到 rule convention.

Maps every config-param read to the rules that consume it and reports:
  SHARED   one key read by >= 2 consuming rules (sections params/run/shell);
           pure aggregator rules (input: only, e.g. ``*_result``) do not count;
  SCOPED   a consuming rule whose key path does not contain its own rule name
           (rule-scoped keys must carry the rule name in the path);
  EXTERNAL tunable-looking config reads outside the Params namespace
           (Procedure/conda/gtf/tmp_dir... belong under Params, rule-scoped);
  HELPERS  global-area functions wrapping config reads (modules.md 623-675:
           reads are full literal chains; input functions exempt — heuristic:
           their names contain 'input');
  RAPPEND  R argparse calls with action="append" AND default=NULL — the R
           argparse package renders that as Python default=[None], so every
           parsed value carries an NA sentinel.

Usage: scripts/audit_rule_params.py [ROOT]   (default /data/16T/luosg/workflow/Omics)
Exit status 1 when any finding is reported.
"""
from __future__ import annotations

import os
import re
import sys
from collections import defaultdict
from typing import Dict, List, Set, Tuple

DEFAULT_ROOT = "/data/16T/luosg/workflow/Omics"
CONSUME_SECTIONS = {"params", "run", "shell"}
STRUCTURAL = {
    "indir", "outdir", "logdir", "ROOT_DIR", "samples", "paired_samples",
    "single_samples", "sample_sams", "sample_groups", "short_names", "outfiles",
    "group_pairs", "genome", "genomes", "env", "Procedure", "tmp_dir", "conda",
    "expdesign", "paired_design", "comparisons", "mzML_dir", "mzml_dir",
    "decoy_dir", "raw_files", "input_vcf", "mzml_files",
}

rule_re = re.compile(r"^rule\s+([A-Za-z0-9_]+)\s*:", re.M)
get_re = re.compile(r"\.\s*get\s*\(")
strmask_re = re.compile(r"([\"'])(?:(?!\1).)*\1")


def _match_paren(text: str, open_pos: int) -> int:
    """Index of the ')' matching text[open_pos] == '(' (last char if unbalanced)."""
    depth, i, quote = 0, open_pos, None
    while i < len(text):
        ch = text[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return len(text) - 1


def _first_arg(text: str, pos: int) -> str:
    """First top-level argument of a .get( call starting just after '('."""
    i = pos
    while i < len(text) and text[i] == " ":
        i += 1
    if i < len(text) and text[i] in "\"'":
        q, j = text[i], i + 1
        while j < len(text):
            if text[j] == "\\":
                j += 2
                continue
            if text[j] == q:
                return text[i : j + 1]
            j += 1
        return text[i:]
    depth, start = 0, i
    while i < len(text):
        ch = text[i]
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            if depth == 0:
                return text[start:i].strip()
            depth -= 1
        elif ch == "," and depth == 0:
            return text[start:i].strip()
        i += 1
    return text[start:].strip()


def _norm_arg(arg: str) -> str:
    """Literal name -> name; wildcards.x -> <x>; anything else -> slot."""
    arg = arg.strip()
    m = re.fullmatch(r"[\"']([A-Za-z0-9_\-]+)[\"']", arg)
    if m:
        return m.group(1)
    m = re.fullmatch(r"wildcards\.(\w+)", arg)
    if m:
        return "<" + m.group(1) + ">"
    return "<expr>"


def chain_path(text: str, start: int) -> List[str]:
    """Top-level .get() chain after *start* as normalized path parts."""
    parts: List[str] = []
    pos = start
    while True:
        m = get_re.search(text, pos)
        if not m or m.start() - pos > 2:
            return parts
        open_p = m.end() - 1
        parts.append(_norm_arg(_first_arg(text, m.end())))
        pos = _match_paren(text, open_p) + 1


def mask_strings(text: str) -> str:
    """Blank out string literals in place (same length) so path-like strings
    ('/analysis/...') never match variable names."""
    return strmask_re.sub(lambda m: " " * len(m.group(0)), text)


def main() -> int:
    root = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_ROOT
    shared: Dict[str, Dict[str, Set[str]]] = defaultdict(lambda: defaultdict(set))
    scoped: List[Tuple[str, str, str]] = []
    external: List[Tuple[str, str]] = []
    helpers: List[Tuple[str, str]] = []
    rappend: List[Tuple[str, str]] = []
    n_rules = n_reads = 0

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d != "docs"]
        for fn in sorted(filenames):
            path = os.path.join(dirpath, fn)
            rel = os.path.relpath(path, root)
            text = open(path, encoding="utf-8", errors="replace").read()
            if not fn.endswith(".smk"):
                if fn.endswith((".r", ".R")):
                    for m in re.finditer(r"action\s*=\s*[\"']append[\"']", text):
                        window = text[max(0, m.start() - 300) : m.start() + 300]
                        if re.search(r"default\s*=\s*NULL", window):
                            rappend.append((rel, text.count("\n", 0, m.start()) + 1))
                continue

            masked = mask_strings(text)
            marks = [(m.start(), m.end(), m.group(1)) for m in rule_re.finditer(text)]
            n_rules += len(marks)

            # module-level Params assignments -> var prefix (fixpoint over derived vars)
            modvars: Dict[str, str] = {}
            changed = True
            while changed:
                changed = False
                for m in re.finditer(r"^([A-Za-z_]\w*)\s*=\s*(.*)$", masked, re.M):
                    name, rhs = m.group(1), m.group(2)
                    if name in modvars:
                        continue
                    seg = re.sub(r"^[\s(]+", "", rhs)
                    if seg.startswith("config.get("):
                        off = rhs.find("config") + len("config")
                        modvars[name] = ".".join(chain_path(text, m.start(2) + off))
                        changed = True
                        continue
                    for var, prefix in modvars.items():
                        mm = re.search(r"\b" + re.escape(var) + r"\b", rhs)
                        if not mm:
                            continue
                        tail = rhs[mm.end() :]
                        if re.match(r"\s*\.\s*get\s*\(", tail):
                            parts = chain_path(rhs, mm.end() + len(var))
                            modvars[name] = prefix + ("." + ".".join(parts) if parts else "")
                        else:
                            modvars[name] = prefix + ".*"
                        changed = True
                        break

            # global-area helpers wrapping config reads (input functions exempt)
            for m in re.finditer(r"^def\s+(\w+)\s*\(", masked, re.M):
                fname = m.group(1)
                if "input" in fname.lower():
                    continue
                nxt = re.search(r"^def\s|^rule\s", masked[m.end() :], re.M)
                body = masked[m.end() : m.end() + (nxt.start() if nxt else len(masked))]
                if "config.get(" in body:
                    helpers.append((rel, fname))

            topline = re.compile(r"^[^\s#]", re.M)
            for i, (s, e, rname) in enumerate(marks):
                nxt = topline.search(text, e)
                end = min(
                    x
                    for x in (
                        nxt.start() if nxt else len(text),
                        marks[i + 1][0] if i + 1 < len(marks) else len(text),
                    )
                )
                body, body_masked = text[s:end], masked[s:end]

                def section_at(off: int) -> str:
                    secs = re.findall(r"^    ([a-z_]+):", body_masked[:off], re.M)
                    return secs[-1] if secs else "other"

                reads: List[Tuple[str, str]] = []
                for m in re.finditer(r"config\.get\(", body_masked):
                    p = ".".join(chain_path(body, m.start() + len("config")))
                    reads.append((p, section_at(m.start())))
                for var, prefix in modvars.items():
                    for m in re.finditer(r"\b" + re.escape(var) + r"\b", body_masked):
                        off = m.start()
                        tail = body_masked[off + len(var) :]
                        if re.match(r"\s*\.\s*get\s*\(", tail):
                            parts = chain_path(body, off + len(var))
                            p = prefix + ("." + ".".join(parts) if parts else "")
                        else:
                            p = prefix
                        reads.append((p, section_at(off)))

                for p, sec in reads:
                    n_reads += 1
                    if sec not in CONSUME_SECTIONS:
                        continue
                    if not p.startswith("Params"):
                        leaf = p.split(".")[-1]
                        if p.split(".")[0] not in STRUCTURAL and leaf not in STRUCTURAL:
                            external.append((rel, p))
                        continue
                    shared[p][rname].add(rel)
                    if rname not in p.split("."):
                        scoped.append((rel, rname, p))

    findings = False
    print("== SHARED: one key consumed by >= 2 rules ==")
    for p in sorted(shared):
        rules = sorted(shared[p])
        if len(rules) >= 2:
            findings = True
            print(f"{p}\t{','.join(rules)}")
    print("\n== SCOPED: consuming rule's name missing from its key path ==")
    for rel, rname, p in scoped:
        findings = True
        print(f"{rel}\t{rname}\t{p}")
    print("\n== EXTERNAL: tunables read outside Params namespace ==")
    for rel, p in external:
        findings = True
        print(f"{rel}\t{p}")
    print("\n== HELPERS: global-area functions wrapping config reads ==")
    for rel, fname in helpers:
        findings = True
        print(f"{rel}\t{fname}")
    print("\n== RAPPEND: R argparse action='append' with default=NULL ==")
    for rel, line in rappend:
        findings = True
        print(f"{rel}:{line}")
    print(f"\ntotals: {n_rules} rules, {n_reads} param reads")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
