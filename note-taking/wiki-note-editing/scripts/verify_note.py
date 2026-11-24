#!/usr/bin/env python3
"""Wiki 笔记交付校验：结构 + 表格 + 链接目标 + AI 腔词。

用法:
    python3 verify_note.py <笔记.md 路径> [--vault 库根目录]

检查项:
  1. frontmatter 存在且闭合
  2. 标题层级无跳跃（h(n) 后紧跟 h(n+2) 以上算跳跃）
  3. 表格块列数一致、无 '||' 开头行
  4. [[链接]] 目标（去别名/锚点后）在库内存在同名 .md
  5. AI 腔词命中（词表可按需增删；命中只警告，不判失败）

退出码: 0=通过(允许警告), 1=有失败项。
"""
import argparse
import glob
import os
import re
import sys

AI_VOICE_WORDS = [
    "首先", "其次", "赋能", "抓手", "破题", "因果链",
    "一句话定位", "三层拆解", "两个坑", "三笔账", "记忆锚点",
]

def check(path: str, vault: str) -> int:
    lines = open(path, encoding="utf-8").read().splitlines()
    txt = "\n".join(lines)
    failures, warnings = [], []

    # 1) frontmatter
    if not lines or lines[0].strip() != "---":
        failures.append("frontmatter 缺失或未以 --- 开头")
    else:
        try:
            end = lines[1:].index("---") + 1
        except ValueError:
            failures.append("frontmatter 未闭合")

    # 2) 标题层级
    heads = [(i + 1, l) for i, l in enumerate(lines) if re.match(r"^#{1,6} ", l)]
    for k in range(len(heads) - 1):
        lv_now = len(heads[k][1].split(" ")[0])
        lv_next = len(heads[k + 1][1].split(" ")[0])
        if lv_next - lv_now > 1:
            failures.append(
                f"标题层级跳跃: 行{heads[k][0]} h{lv_now} → 行{heads[k + 1][0]} h{lv_next}"
            )

    # 3) 表格块
    block = []
    for i, l in enumerate(lines + [""]):
        if l.startswith("|"):
            block.append((i + 1, l))
        elif block:
            # 只数未转义竖线:表格内 wikilink 别名写 \| 会贡献转义竖线,不算列分隔
            counts = {row.count("|") - row.count("\\|") for _, row in block}
            if len(counts) != 1:
                failures.append(
                    f"表格块(行{block[0][0]}-{block[-1][0]})列数不一致: 竖线数集合{sorted(counts)}"
                )
            for ln, row in block:
                if row.startswith("||"):
                    failures.append(f"行{ln} 以 || 开头")
            block = []

    # 4) [[链接]] 目标存在
    targets = set()
    for m in re.finditer(r"\[\[([^\]|#]+)", txt):
        targets.add(m.group(1).strip().rstrip("\\"))
    for name in sorted(targets):
        # 目标自带扩展名（.svg/.png 等附件）按原名找；纯笔记名补 .md
        pattern = name if "." in os.path.basename(name) else name + ".md"
        hits = glob.glob(os.path.join(vault, "**", pattern), recursive=True)
        if not hits:
            failures.append(f"链接目标不存在: [[{name}]]")

    # 5) AI 腔词
    for w in AI_VOICE_WORDS:
        if w in txt:
            warnings.append(f"AI 腔词命中: 「{w}」x{txt.count(w)}（人工确认语境）")

    print(f"== {path}")
    for f in failures:
        print(f"[FAIL] {f}")
    for w in warnings:
        print(f"[WARN] {w}")
    if not failures:
        print("[OK] 结构/表格/链接全部通过"
              + (f"，{len(warnings)} 条警告" if warnings else ""))
    return 1 if failures else 0

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("note")
    ap.add_argument("--vault", default=os.path.expanduser("~/Work/luosg/work/笔记/Wiki"))
    args = ap.parse_args()
    if not os.path.isfile(args.note):
        print(f"笔记不存在: {args.note}", file=sys.stderr)
        return 1
    return check(args.note, os.path.abspath(args.vault))

if __name__ == "__main__":
    sys.exit(main())
