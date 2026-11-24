#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Loose line-level candidate finder: which master-note segments are truly
missing from the split-out chapters.

Usage: edit SRC, CHAPTER_DIR, OLD_MAP (H1 -> chapter) and optional
SUB_MAP ((H1, H2-prefix) -> chapter, for relocated subsections), then run.
Emits _candidates.json + a human-review text file. Does NOT touch chapters.

Key ideas (see SKILL.md):
- loose() strips LaTeX commands / whitespace / punctuation so reworded
  duplicates collapse to the same skeleton.
- char-bigram inverted index prefilters paragraph candidates; without it
  difflib over all blocks x all paragraphs exceeds any sane timeout.
- survivors still need human review: expect most to be reworded duplicates.
"""
import re, os, unicodedata, json, difflib
from collections import OrderedDict

SRC = '数学笔记old.md'          # the master that is NOT the split base
CHAPTER_DIR = '.'               # dir holding 01.xx.md ... 20.xx.md
OLD_MAP = {
    # 'master H1' -> 'chapter file'
    '方程求解': '01.方程求解.md',
    # ... one entry per master H1; None => no chapter (report, don't drop)
}
SUB_MAP = {
    # (master H1, H2 prefix) -> 'chapter file'   # relocated subsections
    # ('数列', '微积分的应用'): '20.高等数学.md',
}
FUZZY_KEEP = 0.55   # best paragraph ratio below this => candidate survives

def loose(s):
    s = unicodedata.normalize('NFKC', s)
    s = re.sub(r'\\[a-zA-Z]+', '', s)
    s = re.sub(r'\s+', '', s)
    return re.sub(r'[^\w\\]', '', s, flags=re.UNICODE)

def paragraphs(text):
    out, buf = [], []
    for ln in text.split('\n'):
        if ln.strip():
            buf.append(ln)
        elif buf:
            out.append('\n'.join(buf)); buf = []
    if buf:
        out.append('\n'.join(buf))
    return out

def main():
    chapters = OrderedDict()
    for fn in sorted(os.listdir(CHAPTER_DIR)):
        if re.match(r'^\d\d\.', fn):
            with open(os.path.join(CHAPTER_DIR, fn), encoding='utf-8', newline='') as f:
                chapters[fn] = f.read()

    all_paras = [(fn, p, loose(p)) for fn, t in chapters.items()
                 for p in paragraphs(t)]
    inv = {}
    for i, (_, _, pl) in enumerate(all_paras):
        for j in range(len(pl) - 1):
            inv.setdefault(pl[j:j+2], set()).add(i)

    def candidates_for(bl, topk=40):
        cnt = {}
        for j in range(len(bl) - 1):
            for i in inv.get(bl[j:j+2], ()):
                cnt[i] = cnt.get(i, 0) + 1
        if not cnt:
            return []
        n = max(1, len(bl) - 1)
        scored = sorted(cnt.items(), key=lambda kv: -kv[1] / n)
        return [i for i, c in scored[:topk] if c / n > 0.15]

    with open(SRC, encoding='utf-8', newline='') as f:
        master = f.read()

    # split master into H1 sections, tracking H2 for SUB_MAP
    sections, cur_h1, cur_h2, buf = [], None, None, []
    for ln in master.split('\n'):
        m1 = re.match(r'^# (.+?)\r?$', ln)
        if m1:
            if cur_h1 is not None:
                sections.append((cur_h1, cur_h2, buf))
            cur_h1, cur_h2, buf = m1.group(1).strip(), None, []
            continue
        m2 = re.match(r'^## (.+?)\r?$', ln)
        if m2 and cur_h1 in {h1 for h1, _ in SUB_MAP}:
            if cur_h1 is not None:
                sections.append((cur_h1, cur_h2, buf))
            cur_h2, buf = m2.group(1).strip(), [ln]
            continue
        if cur_h1 is not None:
            buf.append(ln)
    if cur_h1 is not None:
        sections.append((cur_h1, cur_h2, buf))

    result = OrderedDict()
    for h1, h2, lines in sections:
        fn = OLD_MAP.get(h1)
        if h2:
            for (oh1, pref), tfn in SUB_MAP.items():
                if oh1 == h1 and h2.startswith(pref):
                    fn = tfn
        if fn is None:
            fn = 'UNMAPPED:%s' % h1
        # group unmatched lines into segments (gap <= 2)
        ch_set = {loose(l) for t in chapters.values() for l in t.split('\n')
                  if len(loose(l)) >= 8}
        segs, cur, last = [], None, -10
        for i, ln in enumerate(lines):
            L = loose(ln)
            if len(L) >= 8 and L in ch_set:
                continue
            if not L:
                continue
            if cur and i - last <= 2:
                cur['lines'].append(ln)
            else:
                if cur:
                    segs.append(cur)
                cur = {'lines': [ln], 'start': i}
            last = i
        if cur:
            segs.append(cur)
        keep = []
        for s in segs:
            bl = loose('\n'.join(s['lines']))
            if len(bl) < 20:
                continue
            best = 0.0
            for i in candidates_for(bl):
                pl = all_paras[i][2]
                r = (difflib.SequenceMatcher(None, bl[:400], pl[:520]).ratio()
                     if abs(len(pl) - len(bl)) > max(150, len(bl))
                     else difflib.SequenceMatcher(None, bl, pl).ratio())
                best = max(best, r)
                if r > 0.92:
                    break
            if best < FUZZY_KEEP:
                keep.append({'start': s['start'], 'ratio': round(best, 2),
                             'text': '\n'.join(s['lines']).strip()})
        if keep:
            result.setdefault(fn, []).append({'h1': h1, 'h2': h2,
                                              'segments': keep})

    with open('_candidates.json', 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    with open('_candidates_review.txt', 'w', encoding='utf-8') as f:
        for fn in sorted(result):
            f.write('\n' + '=' * 70 + '\n## %s\n' % fn)
            for item in result[fn]:
                f.write('\n# %s %s\n' % (item['h1'], item['h2'] or ''))
                for s in item['segments']:
                    f.write('\n--- L%d ratio=%.2f ---\n%s\n' %
                            (s['start'], s['ratio'], s['text'][:800]))
    n = sum(len(s['segments']) for v in result.values() for s in v)
    print('candidates: %d segments across %d targets' % (n, len(result)))
    print('wrote _candidates.json, _candidates_review.txt')

if __name__ == '__main__':
    main()
