#!/usr/bin/env python3
"""Wikisource 渲染 HTML 页 → EPUB3（纯标准库）。

用法:
    python3 build_wikisource_epub.py <pages_dir> <作者> <书名> <输出.epub>

pages_dir 里放按阅读顺序编号的渲染 HTML 页（如 000_仁學.html, 001_...），
来源 action=parse&prop=text。文件名 000_章节名.html 的章节名用作章节标题
（去序号前缀，下划线还原空格）。

坑（详见 SKILL.md）：MediaWiki HTML 不配平 → 栈式配平器；正文 CJK 开头的
裸 '<'（<元…>）XML 解析当标签炸 → 转义非标签 '<'；裸 '&' → 补 &amp;。
"""
import os
import re
import sys
import zipfile
from html import escape
from html.parser import HTMLParser

VOID = {'br', 'hr', 'img', 'meta', 'link', 'input', 'wbr', 'col', 'base',
        'area', 'embed', 'track', 'source'}
IMPLICIT = {'p', 'li', 'td', 'tr', 'th', 'dd', 'dt'}


class Balancer(HTMLParser):
    """容错标签配平：弹栈闭合、EOF 补闭合、隐式闭合块级。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.stack = [], []

    def _attrs(self, attrs):
        return ''.join(
            f' {k}="{escape(v, quote=True)}"' if v is not None else f' {k}'
            for k, v in attrs)

    def _pop_to(self, tag):
        while self.stack:
            t = self.stack.pop()
            self.out.append(f'</{t}>')
            if t == tag:
                break

    def handle_starttag(self, tag, attrs):
        if tag in IMPLICIT and tag in self.stack:
            self._pop_to(tag)
        if tag in VOID:
            self.out.append(f'<{tag}{self._attrs(attrs)} />')
        else:
            self.out.append(f'<{tag}{self._attrs(attrs)}>')
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.out.append(f'<{tag}{self._attrs(attrs)} />')

    def handle_endtag(self, tag):
        if tag in self.stack:
            self._pop_to(tag)

    def handle_data(self, data):
        self.out.append(data)

    def result(self):
        while self.stack:
            self.out.append(f'</{self.stack.pop()}>')
        return ''.join(self.out)


def clean(h: str) -> str:
    h = re.sub(r'<span class="mw-editsection"[^>]*>.*?</span>', '', h, flags=re.S)
    h = re.sub(r'<(script|style)[^>]*>.*?</\1>', '', h, flags=re.S)
    h = re.sub(r'<div class="(printfooter|mw-indicators?)"[^>]*>.*?</div>', '', h, flags=re.S)
    m = re.search(r'<div class="mw-parser-output">(.*)</div>\s*$', h, flags=re.S)
    if m:
        h = m.group(1)
    b = Balancer()
    b.feed(h)
    b.close()
    out = b.result()
    out = re.sub(r'<(?![a-zA-Z/!?])', '&lt;', out)                      # CJK 开头裸 '<'
    out = re.sub(r'&(?!(#\d+|#x[0-9a-fA-F]+|[a-zA-Z][\w]*);)', '&amp;', out)  # 裸 '&'
    return out


def chapter_xhtml(title: str, body: str) -> str:
    return f'''<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="zh-Hant" lang="zh-Hant">
<head><meta charset="utf-8" /><title>{escape(title)}</title>
<link rel="stylesheet" type="text/css" href="style.css" /></head>
<body><h1>{escape(title)}</h1>
{body}
</body></html>'''


CSS = ('body{font-family:serif;line-height:1.8;margin:1em;} '
       'h1{font-size:1.4em;text-align:center;} h2{font-size:1.15em;} '
       'table{border-collapse:collapse;} td,th{border:1px solid #999;padding:2px 6px;}')


def build_epub(pages_dir: str, author: str, title: str, out_path: str) -> int:
    files = sorted(f for f in os.listdir(pages_dir) if f.endswith('.html'))
    if not files:
        raise SystemExit(f"no .html pages in {pages_dir}")
    chapters = []
    for f in files:
        raw = open(os.path.join(pages_dir, f), encoding='utf-8').read()
        t = re.sub(r'^\d+_', '', f)[:-5].replace('_', ' ')
        chapters.append((t, clean(raw)))
    items, spine = [], []
    with zipfile.ZipFile(out_path, 'w') as z:
        z.writestr(zipfile.ZipInfo('mimetype'), 'application/epub+zip',
                   compress_type=zipfile.ZIP_STORED)
        z.writestr('META-INF/container.xml', '''<?xml version="1.0" encoding="utf-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml" /></rootfiles></container>''')
        z.writestr('OEBPS/style.css', CSS)
        for i, (t, body) in enumerate(chapters):
            name = f'ch{i+1:02d}.xhtml'
            z.writestr(f'OEBPS/{name}', chapter_xhtml(t, body))
            items.append(f'<item id="ch{i+1:02d}" href="{name}" media-type="application/xhtml+xml" />')
            spine.append(f'<itemref idref="ch{i+1:02d}" />')
        nav_items = '\n'.join(
            f'<li><a href="ch{i+1:02d}.xhtml">{escape(t)}</a></li>'
            for i, (t, _) in enumerate(chapters))
        z.writestr('OEBPS/nav.xhtml', f'''<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="zh-Hant">
<head><meta charset="utf-8" /><title>目錄</title></head>
<body><nav epub:type="toc"><h1>目錄</h1><ol>{nav_items}</ol></nav></body></html>''')
        z.writestr('OEBPS/content.opf', f'''<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bid">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="bid">urn:uuid:{escape(author)}-{escape(title)}</dc:identifier>
<dc:title>{escape(title)}</dc:title>
<dc:creator>{escape(author)}</dc:creator>
<dc:language>zh-Hant</dc:language>
<meta property="dcterms:modified">2026-01-01T00:00:00Z</meta>
</metadata>
<manifest><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav" />
<item id="css" href="style.css" media-type="text/css" />
{chr(10).join(items)}</manifest>
<spine>{''.join(spine)}</spine></package>''')
    # 验收：mimetype stored + 每个 XML 件可解析
    import xml.etree.ElementTree as ET
    with zipfile.ZipFile(out_path) as z:
        assert z.read('mimetype') == b'application/epub+zip', 'mimetype bad'
        for name in z.namelist():
            if name.endswith(('.xhtml', '.opf', '.xml')):
                ET.fromstring(z.read(name))  # 配平没做好在这里炸
    return len(chapters)


if __name__ == '__main__':
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)
    n = build_epub(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4])
    print(f"OK: {sys.argv[4]} ({n} chapters)")
