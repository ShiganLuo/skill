# 抓取兜底配方（web_extract 配额用尽/失败时）

2026-11 实测有效。web_extract 的 keyless Tavily 有日限（`daily_cap_reached`），web_search 的 Exa/Tavily keyless 也偶发失败——两者都不必等重试窗口，terminal curl 兜底即可。

## 通用配方

```bash
curl -sL --max-time 30 \
  -A "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36" \
  "<url>" -o /tmp/page.html
```

然后 python 剥 HTML（stdlib，无依赖）：

```python
import re, html
raw = open('/tmp/page.html', encoding='utf-8', errors='ignore').read()
txt = re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', raw, flags=re.S|re.I)
txt = re.sub(r'<[^>]+>', '\n', txt)
txt = html.unescape(txt)
lines = [l.strip() for l in txt.splitlines() if l.strip()]
out = '\n'.join(lines)
i = out.find('关键词')   # 定位正文，别全文打印
print(out[max(0,i-500):i+3000])
```

## 站点实测表（2026-11）

| 站点 | curl 效果 | 备注 |
|---|---|---|
| offerseek.ai/jobs/<id> | ✅ 全文（JD 职责/要求/发布时间/官方来源标注） | SPA 壳但内容在 HTML 里 |
| 高校就业网 jsp 页（aeo.uibe.edu.cn 等） | ✅ 全文 | 简章/岗位表/流程/联系方式齐全 |
| wondercv.com 校招页 | ✅ 全文 | 招聘流程时间线、截止日期 |
| 新浪财经公告页 `vCB_AllBulletinDetail.php?stockid=&id=` | ✅ **全文**（不止摘要） | A 股财报/重整公告最佳入口；**编码是 GB18030**——用 UTF-8 解码 + `errors='ignore'` 会静默吞掉全部中文（886KB 页面 grep"分产品"命中 0），必须 `raw.decode('gb18030')`；年报全文（分产品收入/毛利率/成本构成表）都在页内，`text.find('主营业务分行业')` 即可定位 |
| 巨潮/交易所 PDF（cninfo、sse、szse disc） | ✅ 直接 curl 下载 PDF | 用 web_extract 传 PDF URL 也行（PDF 解析不经 Tavily） |
| 全国企业破产重整信息网 pccz.court.gov.cn 文书详情页 | ✅ 标题/案号/法院/公开日期 | web_extract 常失败，curl+UA 直取即可；**"债务人"字段会错显别家公司**（站点模板错位），只引标题+案号级信息 |
| yingjiesheng.com | ❌ gzip/二进制乱码 | 跳过，换聚合站 |
| 猎聘详情页 | ❌ 重定向 about:blank | 见 SKILL.md JD 深挖条款 |
| 飞书招聘门户 | ❌ JS 渲染 | 须 browser-use 无头 Chrome |

## 提示

- 搜索后端失败 ≠ 信息不存在：换措辞重试一次（keenable/firecrawl/tavily 后端轮换，同一查询换后端常成功）。
- web_search 的日限与 web_extract 的日限是**独立通道**（2026-11 实测）：搜索撞 Tavily `daily_cap_reached` 时提取照常可用——搜不动就改成拿已知列表页/官网页走 web_extract，别干等限流窗口。
- web_extract 偶发 Exa 瞬时错（`CRAWL_UNKNOWN_ERROR` / `Unrecognized MCP response shape`）≠ 页面不可抓：稍后（隔几轮工具调用）重试**同一批 URL** 常换后端直接成功，失败与成功之间页面没有任何变化。
- curl 下来的搜索摘要（web_search 的 description）本身可当半成品数据用，交叉印证后写入档案。
