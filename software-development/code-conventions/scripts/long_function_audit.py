#!/usr/bin/env python3
"""List Python functions exceeding a line budget under given paths.

Usage:
    long_function_audit.py [PATH ...] [--max-lines N]

Prints ``path -> name(length lines @ line)`` for every function longer than
N lines (default 30). Directories are walked recursively, skipping
__pycache__. Exits 1 when any function exceeds the budget.
"""
from __future__ import annotations

import argparse
import ast
import os
from typing import List, Tuple

Hit = Tuple[str, str, int, int]


def audit_file(path: str, rel: str, max_lines: int) -> List[Hit]:
    """Return (rel, name, length, start_line) for functions over max_lines."""
    with open(path, encoding="utf-8") as fh:
        src = fh.read()
    try:
        tree = ast.parse(src)
    except SyntaxError as exc:
        return [(rel, f"<syntax error: {exc}>", 0, 0)]
    hits: List[Hit] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            length = node.end_lineno - node.lineno + 1
            if length > max_lines:
                hits.append((rel, node.name, length, node.lineno))
    return hits


def collect(target: str, max_lines: int) -> List[Hit]:
    """Audit one file or one directory tree."""
    if os.path.isfile(target):
        return audit_file(target, os.path.basename(target), max_lines)
    hits: List[Hit] = []
    for root, dirs, files in os.walk(target):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for fname in sorted(files):
            if not fname.endswith(".py"):
                continue
            path = os.path.join(root, fname)
            hits.extend(audit_file(path, os.path.relpath(path, target),
                                   max_lines))
    return hits


def main() -> int:
    """Parse arguments, audit all targets, print violating functions."""
    parser = argparse.ArgumentParser(
        description="List Python functions over a line budget.")
    parser.add_argument("paths", nargs="+", help="files or directories to audit")
    parser.add_argument("--max-lines", type=int, default=30,
                        help="flag functions longer than this many lines")
    args = parser.parse_args()
    hits: List[Hit] = []
    for target in args.paths:
        hits.extend(collect(target, args.max_lines))
    for rel, name, length, line in sorted(hits):
        print(f"{rel} -> {name}({length} lines @ L{line})")
    return 1 if hits else 0


if __name__ == "__main__":
    raise SystemExit(main())
