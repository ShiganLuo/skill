---
name: public-domain-ebook-collection
description: Use when batch-downloading public-domain books to a folder.
version: 1.0.0
author: luosg
license: MIT
metadata:
  hermes:
    tags: [research, ebooks, archive.org, wikisource, epub, public-domain]
    related_skills: [blocked-page-recovery, ngs-data-download]
---

# 公版书籍批量收集与 EPUB 组装

## When to Use

- 用户要"批量下载 XX 相关书籍/文献"到某资料目录，或收集某主题的公版书目
- 需要把"目录页+子页面"型 Wikisource 作品拼装成整书 EPUB，或把渲染 HTML 打包成 EPUB3
- 不适用：在版版权书下载（只告知版权边界）；单篇论文/网页获取（用 web_search/web_extract）

场景：用户要"批量下载 XX 相关书籍"到某资料目录（如 research-group/research/历史）。
产出 = 书籍文件（PDF/EPUB）+ 同目录 `清单.md`。案例：2026-11-10 近现代史书目，
IA 扫描 PDF 9 种 + Wikisource 中文典籍 8 种制成 EPUB，全程公版源。
API 细节与排障实录见 `references/source-apis-and-pitfalls.md`；EPUB 打包器
`scripts/build_epub.py`（纯标准库，含 HTML 配平与转义、生成后自校验）。

## 版权边界（先立规矩，再动手）

- 只取公版/开放获取：作者卒年 >50 年（中国口径）；美国 1930 年前出版物已入公有领域；
  IA 条目明确 publicdomain/open access。
- 不碰 libgen/z-lib/Anna's Archive 等盗版源。IA 上 `fanqienovel-*`、`cwfap-archive` 等
  用户搬运件（小说站转存）也跳过——公版作品宁找正规图书馆扫描件。
- 在版版权书（如《剑桥中国史》）如实告知无法合法批量获取，不代找盗版。
- 清单里逐本写公版依据（作者卒年/出版年份）。

## 来源与检索

### Internet Archive（英文老书主力，扫描 PDF）

- advancedsearch API 检索（按 downloads 降序）+ `/metadata/<id>` 逐条核：files 列表找
  `*.pdf`；`access-restricted-item` 为 true = 借阅件不可批量下载，跳过；collection 含
  cdl / americana / robarts / toronto / millionbooks / universallibrary = 图书馆公版扫描（干净）。
- 下载直链 `https://archive.org/download/<id>/<file>`，中文文件名要百分号编码。
- 元数据常缺 year/creator；书名撞车看 author 消歧（"The awakening of china" 有
  Dolsen 1926 与 W.A.P. Martin 1907 两种）。`cu31924*`、`*uoft` 系列是标准老公版扫描。

### 中文书：zh.wikisource 校勘文本（现代以前著作多数已转录）

- 消歧义陷阱：标题页可能是消歧义页（`勸學篇` → 真条目 `勸學篇 (張之洞)`）——先看渲染
  内容里有没有"消歧义页"字样，再落子。
- 结构二分：①整书单页（渲染正文 5 万字+，如仁學）；②主页=目录索引 + 子页面
  （三民主義 17 讲、天演論 38 页）。子页用 `list=allpages&apprefix=<书名>/` 列；
  **阅读顺序以主页 wikitext 里 `[[书名/子页]]` 链接出现顺序为准**（主页没链接就按中文
  数字自然序：導言一…十八、卷一…、第一節…）。
- 残本要认账：大同書只转录甲乙部、戊戌政變記缺卷七卷八——组装现有页 + 清单标注残缺，
  别硬凑也别删掉不提。
- 取正文用 `action=parse&prop=text`（渲染 HTML，不是 wikitext）。

## 网络与限流（本机实测）

- archive.org 直连不通 → urllib/curl 走 `-x http://127.0.0.1:7897`。
- Wikimedia API 必须带 User-Agent（否则 403）；连打会 429——每请求间隔 1.2–2s，
  出错按 6+10n 秒退避重试 5 次。
- 大 PDF 下载会死于代理 TLS 抖动（curl 35）：循环里
  `curl -x <proxy> -L --retry 6 --retry-all-errors --retry-delay 3 -C - -o <file> <url>`
  断点续传 + 坏块绕过（下完校验 `%PDF` 头 + 尾部 `%%EOF`，不合格移开重下）。

## EPUB 组装（无 pandoc/ebook-convert 也可：纯标准库）

用 `scripts/build_epub.py`。三个实测坑：

1. **MediaWiki 渲染 HTML 不配平**——直接塞 XHTML 会 mismatched tag。必须过栈式 Balancer
   （HTMLParser：p/li/td 等隐式闭合、void 元素自闭、EOF 补闭、杂散闭标签丢弃）。
2. **CJK 裸 `<` 陷阱**：正文里的 `<元…` 对 HTMLParser/正则都是**文本**，对 XML 解析器
   （expat/ElementTree）是**标签**——症状：ET 报 "mismatched tag" 而正则栈扫描说配平。
   修复：配平后 `<` 不跟 `[a-zA-Z/!?]` 的一律转 `&lt;`。定位手段：expat 事件回放看野标签名。
3. **裸 `&`** 同理补 `&amp;`（`&(?!(#\d+|#x[0-9a-fA-F]+|[a-zA-Z][\w]*);)`），属性值由
   escape() 处理，别二次转义。

校验铁律：EPUB 内每个 `.xhtml/.opf/.xml` 成员逐个 `ET.fromstring`；`mimetype` 必须是
zip 第一个 entry 且 STORED 不压缩。全部过才算交付。

## 交付与清单

- 命名「作者-书名.pdf/epub」；繁体原貌不转简（古籍惯例，清单注明）。
- `清单.md`：文件 | 作者 | 说明 | 来源 URL，外加公版依据与残缺说明；"没动留给你定"
  风格照 wiki-note-editing 惯例（数据残缺、卷帙缺漏逐条列）。
- 报数与实际核对（文件数、%PDF、%%EOF、XML OK 全部实测后才报）。
