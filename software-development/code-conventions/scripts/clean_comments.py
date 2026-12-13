#!/usr/bin/env python3
"""按 code-conventions 的注释策略清理仓库注释。

用法: python3 clean_comments.py /path/to/repo
保留:docstring(不动)、shebang、coding cookie、pragma(noaq/type:/fmt:/
shellcheck)、署名/版权头、R roxygen(#')、函数/rule 头注释块、无 docstring
文件的首个文件头注释块。删除:其余全部注释(行内解释、区块分隔、缘由
背景、快照复述)与行尾注释(pragma 等除外)。
"""
import io
import os
import re
import sys
import tokenize

EXTS = {".py", ".smk", ".R", ".r", ".sh"}
SKIP_DIRS = {".git", "__pycache__", ".snakemake", "node_modules"}

KEEP_RE = re.compile(
    r"^\s*#\s*(Author|Authors|Email|GitHub|Copyright|License|@license|"
    r"Created|Maintainer|TODO|FIXME|XXX)\b", re.I)
PRAGMA_RE = re.compile(r"(noqa|type:\s*(ignore|:)|fmt:\s*|pyright|isort:|"
                       r"shellcheck|pragma:|pylint:|nosec|isort:skip)")
SHEBANG_RE = re.compile(r"^#!")
CODING_RE = re.compile(r"^#.*coding[:=]\s*[-\w.]+")
SEP_RE = re.compile(r"^\s*#\s*[-=_]{3,}\s*$")
PY_HEAD_RE = re.compile(r"^\s*(async\s+def\s|def\s|class\s|@|rule\s|checkpoint\s)")
R_FUNC_RE = re.compile(r"^\s*[\w.]+(\s*<-|\s*=)\s*function\b|^\s*set(Method|Generic|Class)\b")
SH_FUNC_RE = re.compile(r"^\s*(function\s+)?[\w:.-]+\s*\(\s*\)\s*\{?")


def is_kept_line(text, roxygen_ok=False):
    if SHEBANG_RE.match(text) or CODING_RE.match(text):
        return True
    if PRAGMA_RE.search(text):
        return True
    if KEEP_RE.match(text):
        return True
    if roxygen_ok and text.lstrip().startswith("#'"):
        return True
    return False


def _blocks(rows_set):
    blocks, cur = [], []
    for r in sorted(rows_set):
        if cur and r == cur[-1] + 1:
            cur.append(r)
        else:
            if cur:
                blocks.append(cur)
            cur = [r]
    if cur:
        blocks.append(cur)
    return blocks


def process_python(src):
    toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
    lines = src.splitlines(keepends=True)
    comments = []
    for t in toks:
        if t.type == tokenize.COMMENT:
            prefix = lines[t.start[0] - 1][:t.start[1]]
            comments.append((t.start[0], t.start[1], t.string, prefix.strip() == ""))
    code_rows = {t.start[0] for t in toks
                 if t.type not in (tokenize.COMMENT, tokenize.NL,
                                   tokenize.NEWLINE, tokenize.INDENT,
                                   tokenize.DEDENT, tokenize.ENDMARKER,
                                   tokenize.ENCODING)}
    has_docstring = any(t.type == tokenize.STRING and t.start[0] <= 2 for t in toks[:5])
    full = {r: txt for r, _c, txt, is_full in comments if is_full}
    trailing = [(r, c, txt) for r, c, txt, is_full in comments if not is_full]
    keep_rows = set()
    blocks = _blocks(set(full))
    for blk in blocks:
        texts = [full[r] for r in blk]
        if all(is_kept_line(t) for t in texts):
            keep_rows.update(blk)
            continue
        if any(SEP_RE.match(t) for t in texts):
            continue
        nc = blk[-1] + 1
        while nc not in code_rows and nc <= len(lines):
            nc += 1
        if nc == blk[-1] + 1 and nc <= len(lines) and PY_HEAD_RE.match(lines[nc - 1]):
            keep_rows.update(blk)
            continue
        if blk == blocks[0] and blk[0] <= 3 and not has_docstring:
            keep_rows.update(blk)
    out, deleted = [], 0
    for idx, line in enumerate(lines, 1):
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


def process_linebased(src, lang):
    roxygen_ok = lang == "R"
    head_re = R_FUNC_RE if lang == "R" else SH_FUNC_RE
    lines = src.splitlines(keepends=True)
    full = {i: ln for i, ln in enumerate(lines, 1)
            if ln.lstrip().startswith("#") and not ln.lstrip().startswith("#!")}
    code_rows = set()
    heredoc_end = None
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
            code_rows.add(i)
    keep_rows = set()
    blocks = _blocks(set(full))
    for blk in blocks:
        texts = [full[r].rstrip("\n") for r in blk]
        if all(is_kept_line(t, roxygen_ok) for t in texts):
            keep_rows.update(blk)
            continue
        if any(SEP_RE.match(t) for t in texts):
            continue
        nc = blk[-1] + 1
        while nc not in code_rows and nc <= len(lines):
            nc += 1
        if nc == blk[-1] + 1 and nc <= len(lines) and head_re.match(lines[nc - 1]):
            keep_rows.update(blk)
            continue
        if blk == blocks[0] and blk[0] <= 3:
            keep_rows.update(blk)
    out, deleted = [], 0
    heredoc_end = None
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
    repo = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
    changed, total = [], 0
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
                new, nd = process_linebased(src, "R" if ext in (".R", ".r") else "sh")
            if new != src:
                open(path, "w", encoding="utf-8").write(new)
                changed.append((path, nd))
                total += nd
    for p, nd in changed:
        print(f"{nd:5d}  {os.path.relpath(p, repo)}")
    print(f"\n{len(changed)} files, {total} comment lines removed")


if __name__ == "__main__":
    main()
