#!/usr/bin/env python3
"""按标题关键词定位 Zotero 本地 PDF 并抽取摘要。

用法:
    python3 zotero_pdf_lookup.py <标题关键词> [更多关键词...]
    python3 zotero_pdf_lookup.py --citekey @collinsStructuralVariationReference2020 <标题片段>

流程(2026-11 端粒/批2 小综述实案固化):
  zotero.sqlite 的 itemAttachments.path = 'storage:文件名' 实际落盘在
  <Zotero>/storage/<附件key>/文件名,附件 key 查 items 表(与 parentItem 联查 title);
  找到 PDF 后 pdftotext -f 1 -l 2 抽首页,正则截 Abstract..Introduction 段。

环境:
  ZOTERO_DIR  Zotero 数据目录(默认 /home/luosg/Work/luosg/Zotero)
  只读安全:先 copy sqlite 到临时文件再连,不锁用户的 Zotero。

退出码:0 找到并打印;1 未找到 PDF;2 参数/环境错误。
"""
import argparse
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile


def find_pdf(cur, frag: str):
    rows = cur.execute(
        """
        SELECT ai.key, ia.path, v.value
        FROM itemAttachments ia
        JOIN items ai ON ai.itemID = ia.itemID
        JOIN items i ON i.itemID = ia.parentItemID
        JOIN itemData id ON id.itemID = i.itemID
          AND id.fieldID = (SELECT fieldID FROM fields WHERE fieldName = 'title')
        JOIN itemDataValues v ON v.valueID = id.valueID
        WHERE LOWER(v.value) LIKE ? AND ia.contentType = 'application/pdf'
        """,
        (f"%{frag.lower()}%",),
    ).fetchall()
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("keywords", nargs="+", help="标题关键词(按顺序放宽)")
    ap.add_argument("--pages", type=int, default=2, help="pdftotext 页数(默认 2)")
    ap.add_argument("--chars", type=int, default=1200, help="摘要截断长度(默认 1200)")
    args = ap.parse_args()

    zdir = os.environ.get("ZOTERO_DIR", "/home/luosg/Work/luosg/Zotero")
    db = os.path.join(zdir, "zotero.sqlite")
    if not os.path.exists(db):
        print(f"zotero.sqlite 不存在: {db}", file=sys.stderr)
        return 2

    tmp = os.path.join(tempfile.gettempdir(), "zotero_ro_lookup.sqlite")
    shutil.copy(db, tmp)
    con = sqlite3.connect(tmp)
    cur = con.cursor()

    for frag in args.keywords:
        for key, path, title in find_pdf(cur, frag):
            fname = path.split(":", 1)[1] if ":" in path else path
            pdf = os.path.join(zdir, "storage", key, fname)
            if not os.path.exists(pdf):
                continue
            r = subprocess.run(
                ["pdftotext", "-f", "1", "-l", str(args.pages), pdf, "-"],
                capture_output=True, text=True, errors="replace",
            )
            text = re.sub(r"\s+", " ", r.stdout)
            m = re.search(
                r"(?:Abstract|ABSTRACT|Summary|SUMMARY)\s*(.{250,2000}?)"
                r"(?:Introduction|INTRODUCTION|Keywords|KEYWORDS|Background:|1\.|©)",
                text,
            )
            seg = (m.group(1) if m else text[: args.chars])[: args.chars]
            print(f"PDF: {pdf}")
            print(f"匹配标题: {title}")
            print(f"--- 摘要/首页 ---\n{seg.strip()}")
            con.close()
            return 0
    con.close()
    print("未找到匹配 PDF(放宽关键词或检查 Zotero 是否有附件)", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
