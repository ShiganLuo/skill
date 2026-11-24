#!/usr/bin/env python3
"""Verify a vault folder overview/MOC index the way Obsidian resolves links.

Usage: python verify_overview_index.py /path/to/Index.md

Resolution order (mirrors Obsidian):
  1. relative to the INDEX FILE's directory (short local paths)
  2. relative to each ancestor of the index dir (full vault paths like
     `Wiki/ScienceEngineering/.../Tools` written by Obsidian auto-rewrite)
  3. basename search across the vault (root = nearest ancestor with
     `.obsidian`; bare `[[anndata]]` shortest-path links resolve here)
Alias after the first unescaped '|' or '\\|' is dropped, #anchors dropped,
code fences stripped so shell [[ ]] never counts.

Coverage: every .md under the index folder (minus the index itself, minus
*_Attachments) must appear as some link's basename -> UNREF review list.

Exit 1 only if BROKEN links exist; AMBIG (basename matches >1 file) and
UNREF are informational review lists, not defects.
"""
import os
import re
import sys


def strip_fences(text: str) -> str:
    return re.sub(r"```.*?```", "", text, flags=re.S)


def link_targets(text: str):
    """Yield link targets: alias split on first unescaped pipe, anchor dropped."""
    for m in re.finditer(r"\[\[([^\]]+?)\]\]", strip_fences(text)):
        raw = m.group(1)
        target = re.split(r"\\\||(?<!\\)\|", raw)[0]
        target = target.split("#", 1)[0].strip()
        if target:
            yield target


def ancestors(base: str, cap: int = 12):
    """base itself first, then each parent, capped."""
    out, cur = [], base
    for _ in range(cap):
        out.append(cur)
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return out


def find_vault_root(base: str):
    for d in ancestors(base):
        if os.path.isdir(os.path.join(d, ".obsidian")):
            return d
    return None


def build_basename_index(root: str):
    """basename (sans .md) -> [full paths], skipping attachment dirs."""
    idx = {}
    for r, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not d.endswith("_Attachments")]
        for f in files:
            if f.endswith(".md"):
                idx.setdefault(f[:-3], []).append(os.path.join(r, f))
    return idx


def resolve(base: str, target: str, chain, basename_idx):
    """Return (path_or_None, note). note in {'', 'ambig'}."""
    if os.path.isabs(target):
        for probe in (target, target + ".md"):
            if os.path.exists(probe):
                return probe, ""
        return None, ""
    # 1) index-dir relative
    for probe in (os.path.join(base, target), os.path.join(base, target + ".md")):
        if os.path.exists(probe):
            return probe, ""
    # 2) ancestor-relative (vault-full paths)
    for anc in chain[1:]:
        for probe in (os.path.join(anc, target), os.path.join(anc, target + ".md")):
            if os.path.exists(probe):
                return probe, ""
    # 3) basename search (Obsidian shortest-path links)
    if "/" not in target and os.sep not in target:
        hits = basename_idx.get(target, [])
        if len(hits) == 1:
            return hits[0], ""
        if len(hits) > 1:
            return hits[0], "ambig"
    return None, ""


def main(index_path: str) -> int:
    index_path = os.path.abspath(index_path)
    if not os.path.isfile(index_path):
        print(f"index not found: {index_path}")
        return 2
    base = os.path.dirname(index_path)
    with open(index_path, encoding="utf-8") as fh:
        text = fh.read()

    chain = ancestors(base)
    vroot = find_vault_root(base)
    bidx = build_basename_index(vroot) if vroot else build_basename_index(base)

    targets = list(link_targets(text))
    uniq = sorted(set(targets))

    broken, ambig = [], []
    for t in uniq:
        path, note = resolve(base, t, chain, bidx)
        if path is None:
            broken.append(t)
        elif note == "ambig":
            ambig.append(t)

    print(f"index : {index_path}")
    print(f"vault : {vroot or '(no .obsidian found; basename search scoped to index dir)'}")
    print(f"links : {len(uniq)} unique ({len(targets)} total), "
          f"broken: {len(broken)}, ambiguous-basename: {len(ambig)}")
    for b in broken:
        print(f"  BROKEN: {b}")
    for a in ambig:
        print(f"  AMBIG : {a}  (basename matches >1 file; Obsidian picks one)")

    linked_basenames = {os.path.basename(t) for t in targets}
    notes = []
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if not d.endswith("_Attachments")]
        for f in files:
            if f.endswith(".md") and os.path.join(root, f) != index_path:
                notes.append(os.path.relpath(os.path.join(root, f), base))
    unref = sorted(n for n in notes
                   if os.path.basename(n)[:-3] not in linked_basenames)
    print(f"notes : {len(notes)}, unreferenced: {len(unref)}  (review list, not defects)")
    for u in unref:
        print(f"  UNREF: {u}")

    return 1 if broken else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
