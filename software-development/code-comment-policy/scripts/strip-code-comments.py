#!/usr/bin/env python3
"""Strip code comments per a repo comment policy (docstrings-only style).

Usage: python3 strip-code-comments.py /path/to/repo
Keeps: docstrings, shebangs, coding cookies, pragmas (noqa/type:/fmt:/
pyright/shellcheck/pragma:), author/copyright/license headers, R roxygen
(#'), function/rule-head comment blocks, first file-head block when the file
has no docstring. Deletes: all other comments, and trailing comments
(pragma lines kept whole). Python/.smk via tokenize (string-safe); R/sh via
line scan with quote guard and heredoc skipping. See SKILL.md for the
verification matrix to run afterwards.
"""
import io
import os
import re
import sys
import tokenize

EXTS = {".py", ".smk", ".R", ".r", ".sh"}
SKIP_DIRS = {".git", "__pycache__", ".snakemake", "node_modules", ".venv", "venv"}
KEEP_RE = re.compile(
    r"^\s*#\s*(Author|Authors|Email|GitHub|Copyright|License|@license|"
    r"Created|Maintainer|TODO|FIXME|XXX)\b", re.I)
PRAGMA_RE = re.compile(
    r"(noqa|type:\s*(ignore|:)|fmt:\s*|pyright|isort:|shellcheck|pragma:|"
    r"pylint:|nosec)")
SHEBANG_RE = re.compile(r"^#!")
CODING_RE = re.compile(r"^#.*coding[:=]\s*[-\w.]+")
SEP_RE = re.compile(r"^\s*#\s*[-=_]{3,}\s*$")
PY_HEAD_RE = re.compile(r"^\s*(async\s+def\s|def\s|class\s|@|rule\s|checkpoint\s)")
R_FUNC_RE = re.compile(
    r"^\s*[\w.]+(\s*<-|\s*=)\s*function\b|^\s*set(Method|Generic|Class)\b")
SH_FUNC_RE = re.compile(r"^\s*(function\s+)?[\w:.-]+\s*\(\s*\)\s*\{?")


def is_kept_line(text: str, roxygen_ok: bool = False) -> bool:
    if SHEBANG_RE.match(text) or CODING_RE.match(text):
        return True
    if PRAGMA_RE.search(text) or KEEP_RE.match(text):
        return True
    return bool(roxygen_ok and text.lstrip().startswith("#'"))


def comment_blocks(full_rows):
    blocks, cur = [], []
    for r in sorted(full_rows):
        if cur and r == cur[-1] + 1:
            cur.append(r)
        else:
            if cur:
                blocks.append(cur)
            cur = [r]
    if cur:
        blocks.append(cur)
    return blocks


def process_python(src: str):
    toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
    rows = src.splitlines(keepends=True)
    code_rows = sorted({t.start[0] for t in toks if t.type not in (
        tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT,
        tokenize.DEDENT, tokenize.ENDMARKER, tokenize.ENCODING)})
    code_set = set(code_rows)
    has_docstring = any(t.type == tokenize.STRING and t.start[0] <= 2
                        for t in toks[:5])
    full, trailing = {}, []
    for t in toks:
        if t.type != tokenize.COMMENT:
            continue
        line = rows[t.start[0] - 1]
        if line[:t.start[1]].strip() == "":
            full[t.start[0]] = t.string
        else:
            trailing.append((t.start[0], t.start[1], t.string))

    keep_rows = set()
    for bi, blk in enumerate(comment_blocks(full)):
        texts = [full[r] for r in blk]
        if all(is_kept_line(t) for t in texts):
            keep_rows.update(blk)
            continue
        if any(SEP_RE.match(t) for t in texts):
            pass
        else:
            nc = blk[-1] + 1
            while nc not in code_set and nc <= len(rows):
                nc += 1
            if nc == blk[-1] + 1 and nc <= len(rows) and PY_HEAD_RE.match(rows[nc - 1]):
                keep_rows.update(blk)
                continue
        if bi == 0 and not has_docstring and blk[0] <= 3:
            keep_rows.update(blk)

    out, deleted = [], 0
    for idx, line in enumerate(rows, 1):
        if idx in full:
            if idx in keep_rows or is_kept_line(full[idx]):
                out.append(line)
            else:
                deleted += 1
            continue
        hit = next((c for c in trailing if c[0] == idx), None)
        if hit and not is_kept_line(hit[2]):
            out.append(line[:hit[1]].rstrip() + "\n")
            deleted += 1
        else:
            out.append(line)
    return "".join(out), deleted


def process_linebased(src: str, lang: str):
    roxygen_ok = lang == "R"
    head_re = R_FUNC_RE if lang == "R" else SH_FUNC_RE
    lines = src.splitlines(keepends=True)

    code_rows, heredoc_end = [], None
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        if heredoc_end:
            if s == heredoc_end:
                heredoc_end = None
            continue
        if lang == "sh":
            m = re.search(r"<<-?\s*['\"]?([\w.]+)['\"]?", ln)
            if m:
                heredoc_end = m.group(1)
        if s and not s.startswith("#"):
            code_rows.append(i)
    code_set = set(code_rows)

    full = {i: ln for i, ln in enumerate(lines, 1)
            if ln.lstrip().startswith("#") and not ln.lstrip().startswith("#!")}
    keep_rows = set()
    for bi, blk in enumerate(comment_blocks(full)):
        texts = [full[r].rstrip("\n") for r in blk]
        if all(is_kept_line(t, roxygen_ok) for t in texts):
            keep_rows.update(blk)
            continue
        if any(SEP_RE.match(t) for t in texts):
            continue
        nc = blk[-1] + 1
        while nc not in code_set and nc <= len(lines):
            nc += 1
        if nc == blk[-1] + 1 and nc <= len(lines) and head_re.match(lines[nc - 1]):
            keep_rows.update(blk)
            continue
        if bi == 0 and blk[0] <= 3:
            keep_rows.update(blk)

    out, deleted, heredoc_end = [], 0, None
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        if heredoc_end:
            out.append(ln)
            if s == heredoc_end:
                heredoc_end = None
            continue
        if lang == "sh":
            m = re.search(r"<<-?\s*['\"]?([\w.]+)['\"]?", ln)
            if m:
                heredoc_end = m.group(1)
        if i in full:
            if i in keep_rows or is_kept_line(full[i], roxygen_ok):
                out.append(ln)
            else:
                deleted += 1
            continue
        body = ln.rstrip("\n")
        m = re.search(r"\s+#\s?.*$", body)
        if m and not is_kept_line(body[m.start():], roxygen_ok) \
                and '"' not in body[:m.start()] and "'" not in body[:m.start()]:
            out.append(body[:m.start()].rstrip() + "\n")
            deleted += 1
        else:
            out.append(ln)
    return "".join(out), deleted


def main():
    repo = os.path.abspath(sys.argv[1])
    total, nfiles = 0, 0
    for root, dirs, files in os.walk(repo):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for fn in sorted(files):
            ext = os.path.splitext(fn)[1]
            if ext not in EXTS:
                continue
            path = os.path.join(root, fn)
            src = open(path, encoding="utf-8").read()
            if ext in (".py", ".smk"):
                try:
                    new, nd = process_python(src)
                except tokenize.TokenError as e:
                    print(f"SKIP(tokenize) {path}: {e}")
                    continue
            else:
                new, nd = process_linebased(
                    src, "R" if ext in (".R", ".r") else "sh")
            if new != src:
                open(path, "w", encoding="utf-8").write(new)
                nfiles += 1
                total += nd
                print(f"{nd:5d}  {os.path.relpath(path, repo)}")
    print(f"\n{nfiles} files, {total} comment lines removed")


if __name__ == "__main__":
    main()
