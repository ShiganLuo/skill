#!/usr/bin/env python3
"""HTML 章节 → EPUB3，纯标准库（无 pandoc/calibre 依赖）。

用法:
    python3 build_epub.py SPEC.json OUT_DIR

SPEC.json 形如:
    {"book": "天演論", "author": "嚴復", "title": "天演論",
     "chapters": [{"title": "導言一", "html": "/path/001_....html"}, ...]}

产出 OUT_DIR/<author>-<title>.epub。生成后对 EPUB 内全部 .xhtml/.opf/.xml
成员做 ElementTree 校验；任何坏成员会列出并以非零码退出。

内置三个实测坑的处理（详见 skill 正文与 references/source-apis-and-pitfalls.md）：
1. MediaWiki 渲染 HTML 不配平 → 栈式 Balancer 重排；
2. CJK 裸 '<'（<元…）→ &lt;；3. 裸 '&' → &amp;。
"""
import json
import os
import re
import sys
import zipfile
from html import escape
from html.parser import HTMLParser

import xml.etree.ElementTree as ET

VOID = {'br', 'hr', 'img', 'meta', 'link', 'input', 'wbr', 'col', 'base', 'area', 'embed', 'track', 'source'}
IMPLICIT = {'p', 'li', 'td', 'tr', 'th', 'dd', 'dt'}

CSS = ('body{font-family:serif;line-height:1.8;margin:1em;}'
       'h1{font-size:1.4em;text-align:center;} h2{font-size:1.15em;}'
       'table{border-collapse:collapse;} td,th{border:1px solid #999;padding:2px 6px;}')


class Balancer(HTMLParser):
    """把不配平的 HTML 片段重排成良构 XML：隐式闭合、void 自闭、EOF 补闭、杂散闭标签丢弃。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.stack = [], []

    def _attrs(self, attrs):
        return ''.join(f' {k}="{escape(v, quote=True)}"' if v is not None else f' {k}' for k, v in attrs)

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


def balance(h):
    b = Balancer()
    b.feed(h)
    b.close()
    return b.result()


def xml_safe(h):
    h = re.sub(r'<(?![a-zA-Z/!?])', '&lt;', h)  # CJK 裸 '<'
    h = re.sub(r'&(?!(#\d+|#x[0-9a-fA-F]+|[a-zA-Z][\w]*);)', '&amp;', h)  # 裸 '&'
    return h


def clean(h):
    """MediaWiki parse 输出 → 书章正文片段（去编辑节/页脚，剥 mw-parser-output 壳）。"""
    h = re.sub(r'<span class="mw-editsection"[^>]*>.*?</span>', '', h, flags=re.S)
    h = re.sub(r'<(script|style)[^>]*>.*?</\1>', '', h, flags=re.S)
    h = re.sub(r'<div class="(printfooter|mw-indicators?)"[^>]*>.*?</div>', '', h, flags=re.S)
    m = re.search(r'<div class="mw-parser-output">(.*)</div>\s*$', h, flags=re.S)
    if m:
        h = m.group(1)
    return xml_safe(balance(h))


def chapter_xhtml(title, body):
    return f'''<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="zh-Hant" lang="zh-Hant">
<head><meta charset="utf-8" /><title>{escape(title)}</title>
<link rel="stylesheet" type="text/css" href="style.css" /></head>
<body><h1>{escape(title)}</h1>
{body}
</body></html>'''


def build_epub(out_dir, book, author, title, chapters):
    path = os.path.join(out_dir, f'{author}-{title}.epub')
    items, spine = [], []
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr(zipfile.ZipInfo('mimetype'), 'application/epub+zip', compress_type=zipfile.ZIP_STORED)
        z.writestr('META-INF/container.xml', '''<?xml version="1.0" encoding="utf-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml" /></rootfiles></container>''')
        z.writestr('OEBPS/style.css', CSS)
        for i, (t, body) in enumerate(chapters):
            name = f'ch{i + 1:02d}.xhtml'
            z.writestr(f'OEBPS/{name}', chapter_xhtml(t, body))
            items.append(f'<item id="ch{i + 1:02d}" href="{name}" media-type="application/xhtml+xml" />')
            spine.append(f'<itemref idref="ch{i + 1:02d}" />')
        nav_items = '\n'.join(f'<li><a href="ch{i + 1:02d}.xhtml">{escape(t)}</a></li>' for i, (t, _) in enumerate(chapters))
        z.writestr('OEBPS/nav.xhtml', f'''<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="zh-Hant">
<head><meta charset="utf-8" /><title>目錄</title></head>
<body><nav epub:type="toc"><h1>目錄</h1><ol>{nav_items}</ol></nav></body></html>''')
        z.writestr('OEBPS/content.opf', f'''<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bid">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="bid">urn:uuid:ws-{escape(book)}-{escape(author)}</dc:identifier>
<dc:title>{escape(title)}</dc:title>
<dc:creator>{escape(author)}</dc:creator>
<dc:language>zh-Hant</dc:language>
<meta property="dcterms:modified">2026-01-01T00:00:00Z</meta>
</metadata>
<manifest><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav" />
<item id="css" href="style.css" media-type="text/css" />
{chr(10).join(items)}</manifest>
<spine>{''.join(spine)}</spine></package>''')
    return path


def validate(path):
    bad = []
    with zipfile.ZipFile(path) as z:
        if z.read('mimetype') != b'application/epub+zip':
            bad.append(('mimetype', '内容错误或未以 STORED 存放'))
        for name in z.namelist():
            if name.endswith(('.xhtml', '.opf', '.xml')):
                try:
                    ET.fromstring(z.read(name))
                except Exception as e:  # noqa: BLE001
                    bad.append((name, str(e)[:60]))
    return bad


def main():
    spec = json.load(open(sys.argv[1], encoding='utf-8'))
    out_dir = sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    chapters = [(c['title'], clean(open(c['html'], encoding='utf-8').read())) for c in spec['chapters']]
    path = build_epub(out_dir, spec['book'], spec['author'], spec['title'], chapters)
    bad = validate(path)
    sz = os.path.getsize(path)
    if bad:
        print(f'FAIL {path} ({sz // 1024}KB): {bad}')
        sys.exit(1)
    print(f'OK {path}: {len(chapters)} 章, {sz // 1024}KB, XML 全过')


if __name__ == '__main__':
    main()
