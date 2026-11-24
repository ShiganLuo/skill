# 来源 API 速查与排障实录

## Internet Archive API

```
# 检索（按热度降序）
https://archive.org/advancedsearch.php?q=title:(international relations of the chinese empire)
  &fl[]=identifier&fl[]=title&fl[]=creator&fl[]=year&sort[]=downloads desc&rows=8&output=json

# 逐条核可下载性
https://archive.org/metadata/<identifier>
#   → metadata['access-restricted-item']  true = 借阅件，跳过
#   → files[] 里 *.pdf 的实际文件名（下载直链要用它，别按 id 猜）
#   → collection: cdl/americana/robarts/toronto/millionbooks/universallibrary = 图书馆公版扫描
#                 fanqienovel-*/cwfap-archive = 用户搬运件（小说站转存），弃
下载: https://archive.org/download/<id>/<file>（中文文件名百分号编码：
海国图志.pdf → %E6%B5%B7%E5%9B%BD%E5%9B%BE%E5%BF%97.pdf）
```

已验证可下载的公版条目（2026-11）：internationalrel01/02/03mors（马士三卷）、
chinaunderempre00blan（濮兰德）、TheCivilizationOfChina（翟理斯）、
sunyatsenawakeni00cantuoft（康德黎）、chinaitsstatean00medhgoog（麦都思）、
historyofchristi0000unse_h0o1（赖德烈 1929，0000unse 系但未标 restricted 可下）、
20240529_20240529_0247（海国图志，opensource 集合）。

## zh.wikisource API

```
# 页面/子页存在性 + 渲染体量（消歧义页渲染文本极短，看内容里有无"消歧义页"）
action=parse&prop=text|wikitext&format=json&redirects=1&page=<题名>

# 子页面清单
action=query&list=allpages&apprefix=<题名>/&aplimit=100&format=json

# 正文取渲染 HTML：action=parse&prop=text（别取 wikitext 自己转换）
```

- 必须带 User-Agent（不带 → 403）；连打 → 429，间隔 1.2–2s，退避 6+10n 秒重试 5 次。
- 阅读顺序：主页 wikitext 里 `[[书名/子页]]` 链接顺序最可靠；主页是纯目录时
  allpages 结果是乱序的（卷九排在卷二前），按中文数字自然序重排。
- 备选导出器 ws-export.wmcloud.org（单页→EPUB/PDF），但对"目录页+子页"型书籍只导出
  目录壳，整书组装仍需自己拼。

## 排障实录：ET "mismatched tag" 而正则扫描说配平（2026-11-10）

症状：组装的章节 XHTML 用正则栈扫描（`<(?P<tag>...)` 逐标签配对）完全配平，但
`ET.fromstring` / expat 报 `mismatched tag: line N, column 2`。

定位：用 expat 事件回放（StartElement/EndElement handler 记录 (name, line)），
栈里最后冒出 `('元', 37)`——正文里有 `<元…` 开头的裸 `<`（CJK 字符开头）。
HTMLParser 的 tagfind 要求 `[a-zA-Z]` 开头，把它当**文本**放行；正则同样当文本；
XML 的 NameStartChar 允许 CJK，expat 把它当**标签**打开，后面的 `</p>` 就对不上了。

修复：配平后统一转义——`re.sub(r'<(?![a-zA-Z/!?])', '&lt;', h)` +
`re.sub(r'&(?!(#\d+|#x[0-9a-fA-F]+|[a-zA-Z][\w]*);)', '&amp;', h)`。
教训：**HTML 视角的"良构"和 XML 视角的"良构"不是一回事**，验证必须用 XML 解析器跑，
且栈扫描工具自己也要按 XML 的名字规则（而非 HTML 的）。
