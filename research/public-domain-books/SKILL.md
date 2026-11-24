---
name: public-domain-books
description: Use when downloading public-domain books or making EPUBs.
version: 1.0.0
author: luosg
license: MIT
metadata:
  hermes:
    tags: [books, epub, wikisource, archive-org, research]
    related_skills: [blocked-page-recovery, ngs-data-download]
---

# 公版书收集与电子书组装

给研究目录批量收集公版/开放获取书籍（PDF 下载 + 中文典籍 EPUB 组装）。

## When to Use

- "批量下载 XX 相关书籍到 <目录>"、建专题书库、补全某领域经典著作
- Wikisource / 古籍文本要制成 EPUB、PDF 书单要生成清单
- 不适用于：在版版权书下载——**不碰 libgen / z-library / Anna's Archive 等盗版源**，明确告诉用户只拿公版/开放获取，然后把事情做满

## 版权边界（动手前先划）

- 中国口径：作者卒年 > 50 年（次年 1 月 1 日起公版）；美国口径：1930 年前出版物已公版。民国及以前著作（蒋廷黻、梁启超、严复、马士 Morse、翟理斯 Giles 等）基本都在内
- IA 条目优先选图书馆扫描（collection 含 cdl/robarts/cornell/americana/millionbooks/dli 等）；**用户上传件查来源**（`fanqienovel-*`、`cwfap-archive` 之类小说站转存件 = 盗版搬运，弃用，即便作品本身公版）
- 清单里每本标注"公版依据"（卒年/出版年）+ 来源链接

## 书源与检索

- **archive.org**：`advancedsearch.php?q=...&fl[]=identifier,title,creator,year&output=json` 找条目 → `metadata/<id>` 看 files 里有无 `*.pdf`、`access-restricted-item` 是否为真（借阅件不能批量下）。中文书元数据极差，按中文标题搜命中率低且混杂垃圾件——中文典籍改走 Wikisource
- **zh.wikisource**：清末民初典籍多已校勘转录。**单页全文**（渲染文本 >30KB，如仁學 59K、勸學篇(張之洞) 44K）直接用；**索引页**（主页渲染 <2KB 且 wikitext 链 `[[书名/子页]]`）要拼子页面
- 消歧义坑：`勸學篇` 是消歧义页，真条目在 `勸學篇 (張之洞)`——主页渲染只有几百字节时先看内容是不是 disambig
- 残本要认账：子页面转录不全（大同書仅甲乙部、戊戌政變記缺卷七八）→ 按已转录部分组装 + 清单标"残本，缺 X"，不硬凑

## 抓取怪癖（Wikimedia 系 API）

- **必须带 User-Agent**，否则 403 Forbidden
- 限流 429 常见：每次 API 调用后 `sleep 1.2~1.5s`，失败重试 5 次指数退避（6s 起）；批量抓页分多轮、每轮落盘跳过已抓
- 子页面顺序：优先取主页 wikitext 里的链接序（=阅读顺序）；主页无链接时按中文数字自然序（導言一→十八）自己排
- `action=parse&prop=text` 取渲染 HTML；页面量大时一次任务分 2~3 个 execute_code 调用做，防超时

## EPUB 组装（纯标准库，无需 pandoc/calibre）

用 `scripts/build_wikisource_epub.py`（zipfile + html.parser，EPUB3）：把每页渲染 HTML 清洗、配平、包章节。三个必踩的坑：

1. **MediaWiki HTML 标签不配平**（`<a>` 跨 `</p>` 等）——HTMLParser 做栈式配平器（end 标签弹栈到匹配、EOF 补闭合、隐式闭合 p/li/td）
2. **CJK 开头的裸 `<` 当标签炸**（正文 `<元…>` 这种转录痕迹：正则和 HTMLParser 都当文本，XML 解析器当标签 → "mismatched tag"）——配平后转义 `<(?![a-zA-Z/!?])` → `&lt;`
3. **裸 `&` 与命名实体**——残留 `&` 补 `&amp;`（保留 `&#..;`/`&amp;` 形态），命名实体在 HTMLParser convert_charrefs 下已转字符

验收：zip 里 mimetype 为 stored 首项；每个 .xhtml/.opf 过 `xml.etree.ElementTree.fromstring`（配平没做好当场暴露，别只查 zip 完整性）。

## 下载与验证

- 下载走 `curl -L --retry 6 --retry-all-errors -C -`（断点续传；代理环境下 TLS 抖动常见，首跑半途死过，续传即可）
- 每个 PDF 验 `%PDF` 头 + 尾部 `%%EOF`（截断件头是好的，只有尾检能抓）
- 交付清单 `清单.md`：文件名 | 作者(生卒年) | 原书名/年份 | 来源 URL | 公版依据 | 残缺说明；下载脚手架用完删

## 实操记录

2026-11 research-group/research/历史：17 本（9 IA PDF + 8 Wikisource EPUB）零损坏交付，细节见 `references/历史书库实操记录.md`。
