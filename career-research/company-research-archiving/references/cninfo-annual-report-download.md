# 巨潮/交易所定期报告 PDF 下载配方（年报/半年报/季报）

上市公司「收集 X 历年年报」这类任务的可复跑下载配方。巨潮 hisAnnouncement/query 是纯 JSON API，比新浪财经公告页（GB18030）或交易所 HTML 页更稳，直接出 PDF 直链。

## API（实测可用）

```
POST http://www.cninfo.com.cn/new/hisAnnouncement/query
Header: User-Agent=桌面浏览器, Referer=http://www.cninfo.com.cn/new/commonUrl?url=disclosure/list/notice,
        Content-Type=application/x-www-form-urlencoded; charset=UTF-8, X-Requested-With=XMLHttpRequest
Form:
  pageNum=1  pageSize=30  column=sse  tabName=fulltext  plate=
  stock=<code>,<orgId>        # 如 600873,gssh0600873
  searchkey=  secid=  trade=  seDate=  sortName=  sortType=  isHLtitle=true
  category=category_ndbg_szsh;   # 年度报告，注意结尾分号
```

返回 `j['announcements'][]`，每条有 `announcementTitle`、`announcementTime`(ms epoch)、`adjunctUrl`。
PDF 直链 = `http://static.cninfo.com.cn/` + `adjunctUrl`（如 `finalpage/2026-04-22/1225140873.PDF`）。

### orgId 与 column
- 上交所（600/601/603/605/688 等）：`column=sse`，orgId 约为 `'gssh'+'0'+6位代码`（600873→`gssh060873` 须实测：本例取 `gssh0600873`）。若查回 0 条，去任一公告详情页或 cninfo 股票搜索接口取精确 orgId 再试。
- 深交所：`column=szse`，orgId 前缀 `gssz`。
- 改代码换 `stock=<code>,<orgId>` 即可复用到任意 A 股。
- `http://www.cninfo.com.cn/new/information/topSearch/detailOfQuery`（按代码查 orgId）偶发 500，直接跳过、用 gssh0/gssz0+代码模式试 query 即可。

### category 定期报告类目
| category | 报告 |
|----------|------|
| `category_ndbg_szsh` | 年度报告 |
| `category_bndbg_szsh` | 半年度报告 |
| `category_yjdbg_szsh` | 一季度报告 |
| `category_sjdbg_szsh` | 三季度报告 |

## 过滤（类目会混入非正文件）

`category_ndbg_szsh` 会把摘要、英文版、更正/补充件一并返回，必须按标题过滤才是「中文全文年报」：
- **排除**标题含 `摘要` / `英文` / `更正` / `补充`。
- **保留** `年度报告` 或 `年报` 正文。
- 同一年若有 `（修订）` 版（如 `2018年年度报告（修订）`，晚于原始版发布），**取发布日最新的那条**——它是覆盖原始版的权威件。做法：按年分组、`announcementTime` 最大者胜出。
- 下载后校验：文件头 `data[:4]==b'%PDF'` 且 `len>100000` 才算成功（巨潮偶发回 HTML 错误页）。

## Pitfall：「历年年报」≠ 上市主体全部披露史（借壳壳公司坑）

用户说「收集 X 公司历年年报」时，**不要把该股票代码的全部年报当成 X 的年报**。借壳上市的公司，代码下挂着借壳前的壳公司多年年报，那些是完全不同的公司/主业，标上 X 的名字是错的事实。

真实案例（600873）：简称沿革 西藏明珠→*ST明珠→五洲明珠→**梅花集团**→梅花生物。巨潮 category 返回 2001 年起 56 条，但 2001–2010 是壳公司年报（西藏明珠/五洲明珠），**2011 财年起才是「梅花」口径**。

**判据（下载后必验，别按代码历史想当然划边界）**：`pdftotext -f 1 -l 3 <pdf> - | grep -oE '五洲明珠|梅花(集团|生物)|西藏明珠'`。首屏只出壳公司名 = 那年不是 X 的年报。本例 2010 报告首屏全是「五洲明珠」、2011 才出现「梅花」→ 删掉 2010 那份、边界定在 2011。

- 文件名别硬套当前简称：边界年下载回来的是壳公司报告，命名「梅花生物-2010年年度报告.pdf」= 事实错误，删掉或按真实名重命名。
- 壳公司那段（借壳前历史）如果用户做股权沿革尽调会要，报告里说明「未收集，可补」，别默默丢。

## 命名与清单

- 下载落盘放**公司文件夹下的主题子文件夹**（用户明确要求过「年报单独成一个文件夹」：`<求职公司>/年报/`），清单文件同放子文件夹——别把十几份 PDF 平铺进公司根目录（根目录混着 PPT/图片等材料）。
- 文件名统一 ` <当前简称>-<年份>年年度报告.pdf`（排序整齐；简称沿革写进清单注释即可）。
- 同目录写 `_年报清单.txt`：来源、收集日期、口径说明（哪些年/为何排除）、每份的标题+直链 URL——用户偏好「数据可溯源」。
