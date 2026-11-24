#!/usr/bin/env python3
"""SVG 图解几何碰撞校验:查文字出画布/压框线/被线条穿过/文字互撞。

用法: python3 svg_geom_check.py <file.svg> [more.svg ...]
退出码: 0=干净, 1=有问题(逐条打印)。

背景:vision 检查在无视觉后端时不可靠,几何校验是确定性兜底(SKILL.md
"SVG 画图解必做视觉检查"一节)。假定 SVG 用 <text>/<rect>/<line> 简单图元
(图解框图的惯用画法);曲线(<path>)按其折线近似不了,只查文字与其它文字、
rect 边、line 段的碰撞。字体度量用 fc-match 解析 Noto Sans CJK(含中文图解),
2x 精度测量后除回。
"""
import re
import subprocess
import sys

try:
    from PIL import ImageFont
except ImportError:
    sys.exit("需要 Pillow: pip install pillow")


def find_cjk_font() -> str:
    for q in ("Noto Sans CJK SC", "WenQuanYi Micro Hei", "DejaVu Sans"):
        r = subprocess.run(["fc-match", "-f", "%{file}", q], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    return ""


FONT_PATH = find_cjk_font()


def measure(text: str, size: float) -> float:
    if not FONT_PATH:
        return len(text) * size * 0.6  # 粗略兜底
    font = ImageFont.truetype(FONT_PATH, max(int(size * 2), 8))
    return font.getlength(text) / 2


def parse(svg: str):
    m = re.search(r'<svg[^>]*width="([\d.]+)"[^>]*height="([\d.]+)"', svg)
    if not m:
        m2 = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg)
        W, H = (float(m2.group(1)), float(m2.group(2))) if m2 else (0.0, 0.0)
    else:
        W, H = float(m.group(1)), float(m.group(2))
    texts = []
    for t in re.finditer(
        r'<text x="([-\d.]+)" y="([-\d.]+)"(?: text-anchor="(\w+)")?'
        r'(?: font-size="([\d.]+)")?[^>]*>([^<]*)</text>', svg):
        x, y = float(t.group(1)), float(t.group(2))
        anchor = t.group(3) or "start"
        fs = float(t.group(4) or 14)
        content = t.group(5)
        w = measure(content, fs)
        x0 = x - w / 2 if anchor == "middle" else (x - w if anchor == "end" else x)
        texts.append(((x0, y - fs, x0 + w, y + fs * 0.35), content))
    rects = [tuple(float(g) for g in r.groups())
             for r in re.finditer(r'<rect x="([-\d.]+)" y="([-\d.]+)" width="([\d.]+)" height="([\d.]+)"', svg)]
    lines = [tuple(float(g) for g in r.groups())
             for r in re.finditer(r'<line x1="([-\d.]+)" y1="([-\d.]+)" x2="([-\d.]+)" y2="([-\d.]+)"', svg)]
    return W, H, texts, rects, lines


def seg_hits_rect(x1, y1, x2, y2, bb, n=60):
    for i in range(n + 1):
        t = i / n
        px, py = x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
        if bb[0] < px < bb[2] and bb[1] < py < bb[3]:
            return (px, py)
    return None


def check(path: str) -> int:
    svg = open(path, encoding="utf-8").read()
    W, H, texts, rects, lines = parse(svg)
    probs = []
    if W <= 0 or H <= 0:
        probs.append("无法解析固有宽高(Obsidian 需要 width/height 属性)")
    for bb, c in texts:
        tag = c[:18]
        if W and (bb[0] < 1 or bb[2] > W - 1 or bb[1] < 1 or bb[3] > H - 1):
            probs.append(f"出画布: '{tag}' bbox={tuple(round(v) for v in bb)}")
        for (rx, ry, rw, rh) in rects:
            for ex in (rx, rx + rw):
                if bb[0] < ex < bb[2] and ry <= (bb[1] + bb[3]) / 2 <= ry + rh:
                    probs.append(f"压 rect 竖边 x={ex:.0f}: '{tag}'")
            for ey in (ry, ry + rh):
                if bb[1] < ey < bb[3] and rx <= (bb[0] + bb[2]) / 2 <= rx + rw:
                    probs.append(f"压 rect 横边 y={ey:.0f}: '{tag}'")
        for (x1, y1, x2, y2) in lines:
            hit = seg_hits_rect(x1, y1, x2, y2, bb)
            if hit:
                probs.append(f"line 穿文字 '{tag}' at ({hit[0]:.0f},{hit[1]:.0f})")
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            a, ca = texts[i]
            b, cb = texts[j]
            if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                probs.append(f"文字互撞 '{ca[:12]}' × '{cb[:12]}'")
    print(f"{path}: {'问题 ' + str(len(probs)) if probs else 'OK'}")
    for p in probs:
        print("  ", p)
    return 1 if probs else 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(max(check(p) for p in sys.argv[1:]))
