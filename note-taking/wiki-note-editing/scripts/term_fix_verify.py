#!/usr/bin/env python3
"""term_fix_verify.py <术语名...>:术语文档批量收尾——wikilink 括号配平 +
综述节前补空行 + verify_note.py 校验,一次跑多个术语。

用法: python3 term_fix_verify.py "SV" "CNV" "Tumor metastasis" ...
术语名 = 术语文档文件名去掉 .md(可含空格/斜杠子目录内文件,自动递归查找)。

路径默认对准 luosg 的库;换环境改下面两个常量或设环境变量
VAULT_ROOT / TERM_DIR。
"""
import os
import re
import subprocess
import sys

VAULT = os.environ.get("VAULT_ROOT", "/home/luosg/Work/luosg/work/笔记")
TERM = os.environ.get("TERM_DIR", os.path.join(VAULT, "Wiki/对象/学术名词"))
VERIFY = os.path.expanduser(
    "~/.hermes/skills/note-taking/wiki-note-editing/scripts/verify_note.py"
)


def find_doc(name):
    for root, _dirs, files in os.walk(TERM):
        if name + ".md" in files:
            return os.path.join(root, name + ".md")
    raise FileNotFoundError(name)


def main(argv):
    if not argv:
        print(__doc__)
        return 1
    for name in argv:
        p = find_doc(name)
        t = open(p, encoding="utf-8").read()
        t = t.replace("![[[", "![[").replace("[[[@", "[[@")
        t = t.replace("[[[", "[[").replace("]]]", "]]")
        t = re.sub(r"([^\n])\n## 文献综述", r"\1\n\n## 文献综述", t, count=1)
        open(p, "w", encoding="utf-8").write(t)
        t = open(p, encoding="utf-8").read()
        rel = p[len(VAULT) + 1:]
        r = subprocess.run(
            ["python3", VERIFY, rel, "--vault", VAULT],
            capture_output=True, text=True, cwd=VAULT,
        )
        out = (r.stdout + r.stderr).strip()
        ok = "[OK]" in out
        nrow = len(re.findall(r"^\| \[\[@", t, re.M))
        vmsg = "OK" if ok else out
        print(f"{name}: links={t.count('[[')} x3br={t.count('[[[')} rows={nrow} verify={vmsg}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
