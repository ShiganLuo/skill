#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MkDocs admonition (!!!/???) -> Obsidian callout 规范化 (含既有畸形 callout 修正).

用法: python3 admonition_to_callout.py FILE [FILE ...]
标准: ~/Work/luosg/work/笔记/Setting/Docs/Usages/How-to-Use-Callout.md (类型大小写)
行为: 原地写回(保持各自行尾 CRLF/LF), 每个文件先备份 <file>.bak;
      校验残留 !!!/??? (fence 感知) 与 >[! 缺空格, 有残留则非零退出.
"""
import re, sys, shutil

# 类型大小写按 How-to-Use-Callout.md; 未知类型原样保留并 WARN
TYPE = {'note': 'note', 'abstract': 'abstract', 'info': 'info', 'todo': 'Todo',
        'tip': 'Tip', 'success': 'Success', 'question': 'Question',
        'warning': 'Warning', 'failure': 'Failure', 'danger': 'Danger',
        'bug': 'Bug', 'example': 'Example', 'quote': 'Quote'}

MARKER = re.compile(r'^(?P<mk>!{3}|\?{3})\s+(?P<type>[A-Za-z]+)(?:\s+"(?P<title>[^"]*)")?\s*$')
FENCE = re.compile(r'^\s*(`{3,}|~{3,})(.*)$')
report = []

def transform(lines, depth=0):
    """local 块内转换: 标记处于 local 缩进 0; fence 内的 !!! 不碰。
    返回转换后的行列表(未加外层 > 前缀, 由调用方统一加)。"""
    out, i, fence = [], 0, None
    while i < len(lines):
        l = lines[i]
        m = FENCE.match(l)
        if fence is not None:                      # fence 进行中: 只找闭合
            if (m and set(m.group(1)) == {fence[0]} and len(m.group(1)) >= fence[1]
                    and m.group(2).strip() == ''):
                fence = None
            out.append(l); i += 1; continue
        mk = MARKER.match(l)
        if mk:
            mtype = mk.group('type').lower()
            title = mk.group('title') or ''
            newtype = TYPE.get(mtype, mtype)
            if mtype not in TYPE:
                report.append(f'[WARN] 未知类型 {mtype}: {l!r}')
            hdr = f'> [!{newtype}]' + ('-' if mk.group('mk') == '???' else '')
            if title:
                hdr += ' ' + title
            out.append(hdr)
            report.append(f'[OK] d{depth} {l.strip()}  ->  {hdr}')
            i += 1
            # 收集内容: 空行或缩进>=4 的行
            cand = []
            while i < len(lines) and (lines[i].strip() == '' or lines[i].startswith('    ')):
                cand.append(lines[i]); i += 1
            lead = 0
            while lead < len(cand) and cand[lead].strip() == '':
                lead += 1
            body = cand[lead:]
            trail = []
            while body and body[-1].strip() == '':
                trail.append(body.pop())
            trail.reverse()
            if body:                                # 递归(含嵌套标记), 再加 > 前缀
                inner = transform([x[4:] if x.startswith('    ') else x for x in body], depth + 1)
                for x in inner:
                    out.append('> ' + x if x.strip() else '> ')
            else:                                   # 空 callout: 跟随空行原样保留
                out.extend(cand)
            out.extend(trail)
            continue
        if m:
            fence = (m.group(1)[0], len(m.group(1)))
        out.append(l); i += 1
    return out

def normalize_existing(lines):
    """修正已有但不规范的 Obsidian callout: >[! 补空格 / 内容行补 > 前缀 /
    类型大小写对齐 TYPE / 标题遗留引号去掉。"""
    final, i = [], 0
    while i < len(lines):
        l = lines[i]
        if re.match(r'^>\[!', l) or re.match(r'^> \[!', l):
            if not l.startswith('> '):
                l = '> ' + l[1:]
                report.append(f'[OK] 补空格: {l[:50]}')
            cm = re.match(r'^> \[!([A-Za-z]+)\]', l)
            if cm and cm.group(1) in TYPE and cm.group(1) != TYPE[cm.group(1)]:
                l = l.replace(f'[!{cm.group(1)}]', f'[!{TYPE[cm.group(1)]}]', 1)
                report.append(f'[OK] 类型大小写 -> {l[:50]}')
            l = re.sub(r'^(> \[!\w+\]-?) "([^"]*)"$', r'\1 \2', l)
            final.append(l); i += 1
            while i < len(lines) and lines[i].strip() != '' and not lines[i].startswith('>'):
                final.append('> ' + lines[i])
                report.append(f'[OK] 补前缀: {lines[i][:50]}')
                i += 1
            continue
        final.append(l); i += 1
    return [('> ' + x[1:]) if x.startswith('>[!') else x for x in final]

def verify(lines):
    """fence 感知地查残留 admonition 与缺空格的 >[!。返回 (bad_list)。"""
    bad, fence = [], None
    for n, l in enumerate(lines, 1):
        m = FENCE.match(l)
        if fence is not None:
            if (m and set(m.group(1)) == {fence[0]} and len(m.group(1)) >= fence[1]
                    and m.group(2).strip() == ''):
                fence = None
            continue
        if m:
            fence = (m.group(1)[0], len(m.group(1)))
            continue
        if re.match(r'^\s*(!{3}|\?{3})[ \t]', l) and not l.lstrip().startswith(('+!!!', '-!!!')):
            bad.append((n, 'residual', l))
        if re.match(r'^>\[!', l):
            bad.append((n, 'nospace', l))
    return bad

def process(path):
    shutil.copy2(path, path + '.bak')
    with open(path, encoding='utf-8', newline='') as f:
        raw = f.read()
    eol = '\r\n' if '\r\n' in raw else '\n'
    lines = raw.replace('\r\n', '\n').split('\n')
    n0 = len(lines)
    lines = normalize_existing(transform(lines))
    bad = verify(lines)
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write('\n'.join(lines).replace('\n', eol))
    print(f'== {path}: {n0} -> {len(lines)} 行, 备份 {path}.bak, 残留/缺空格 {len(bad)}')
    for n, kind, l in bad:
        print(f'   [残留 L{n} {kind}] {l[:70]}')
    return len(bad)

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(2)
    total = sum(process(p) for p in sys.argv[1:])
    print('\n'.join(report))
    sys.exit(1 if total else 0)
