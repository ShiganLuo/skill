# docx 字段级手术(Zotero 引文、REF/书签、题注克隆)

毕业论文的正文段落普遍携带 Word 字段:引文是 Zotero 的
`ADDIN ZOTERO_ITEM CSL_CITATION` 域,题注编号是 `SEQ 图/附图 \* ARABIC`
域,交叉引用是 `REF _RefXXXX \h` 域。凡是对这类段落动文字,一律字段级手术,
整段重写是禁区。

## 动手前:字段清单

对每个待编辑段落先跑 instrText 清单,决定手术方式:

```python
fields = re.findall(r'<w:instrText[^>]*>([^<]*)</w:instrText>', p._p.xml)
# ZOTERO_ITEM = 引文域;SEQ 图/附图 = 题注编号;REF _Ref = 交叉引用
```

- 无字段 → 可整段重写(保留首个 run 的 rPr)。
- 有字段 → 只做跨度替换:在 `w:t` 拼接串上定位 old 子串,逐节点裁剪/替换,
  字段的 begin/instrText/separate/end run 一律不碰。替换跨度不得包住域结果
  文本(如 `[12]`),模式边界应正好落在域组两侧。
- 「不碰」包括不重写这些 run 的 `run.text`:python-docx 的文本 setter 会把
  run 的所有非 rPr 子元素(含 fldChar/instrText)清掉——即使赋的是原值也会把
  域拍平成死文字。跨度替换后只对真正变化的 run 赋文本,其余 run 原样保留。
- 域被拍平的识别与重建:被天真 helper 动过的段落会留下「尸体 run」(只有 rPr、
  无文本无域子元素的空 run)。重建域组 = begin fldChar / instrText(照抄原域码,
  如 ` REF _RefXXXX \\h `、` SEQ 附图 \\* ARABIC `) / separate fldChar /
  结果文本 run / end fldChar,rPr 克隆相邻正文 run;重建后按文档序核对
  SEQ 计数与题注一致、全文无「Error! Reference source not found.」。
- 整段重写函数必须先 `assert not p._p.findall('.//w:instrText')`,防呆优先于记忆。

## 新增引文:克隆真 Zotero 域,禁止裸文本 [N]

正文引文是上标 `[N]` 且由 Zotero 管理;裸文本 `[N]` 既丢了上标格式,又会在
Zotero 刷新重排编号时变成孤儿。正确做法:

1. 从已有单条引文域克隆 run 组(begin/instrText/separate/结果 run/end 共 5 个 run):
   扫描 run 序列,以 instrText 含 `ZOTERO_ITEM` 且 plainCitation 匹配者为锚,
   前补 begin、后收至 end。
2. 条目 itemData 从现成的多条合并域里抽(如 `[1-4]` 域的 `citationItems[k]`),
   JSON 解析 instrText 前先剥掉 `ADDIN ZOTERO_ITEM CSL_CITATION ` 前缀
   (strip 后无前导空格,别用带空格的 replace)。用条目独有标题断言选对了条目
   (同主题文献标题可能都含 "totipotent",用 "defined chemical cocktail" 这类
   独有短语断言)。
3. 新域 JSON:`citationID` 换全新值(重复 ID 会被 Zotero 视为同一引文),
   `formattedCitation`/`plainCitation` 设为 `[N]`,单条 `citationItems`。
   json.dumps 生成的 JSON(带空格)Zotero 照常解析;自己的校验正则要写
   `"plainCitation"\s*:\s*"([^"]*)"` 兼容空格。
4. 插入:在新段文本里留一次性标记(如 ⟦CITE⟧),定位含标记的 run,拆成
   前后两个 run,把克隆的域组插在中间。

## 坏 REF(错误!未定义书签。)的修法

该显示串 = REF 域的书签目标丢失(多因题注段被编辑时书签被删)。修复而非删除:

1. 按上下文判定引文的真实目标(如"谱形几乎完全平行(…)")指 96 通道谱图题注)。
2. 在目标题注段补 `bookmarkStart(name=_RefXXXX, id=N)` + `bookmarkEnd(id=N)`,
   name 必须与 REF 域代码里的书签名一致。
3. 把域缓存结果文本从「错误!未定义书签。」改成显示值(如「图 7」);域代码保留,
   F9 后可正常解析。
4. 若怀疑 REF 指向与用户最近手改的不一致(用户可能故意改过指向),先报告矛盾
   再动,不要静默改回。

## 题注克隆会复制书签

deeprcopy 题注段落 XML 会连 `bookmarkStart/bookmarkEnd` 的 name+id 一起复制,
产出重复书签(REF 解析歧义)。每份克隆必须同时改 name 和 id 为唯一名
(附图克隆可命名为 `_RefFUB<N>`);改完用 Counter 扫全文件书签名查重。

## 表题注与 SEQ 域家族断链修复

表题注与图题注同为 SEQ 域家族(`SEQ 表 \\* ARABIC` / `SEQ 图 \\* ARABIC`),各自独立计数。常见断链:某个题注是字面文本(如手工输入的「表 3」),F9 重算时该家族后续 SEQ 域全部前移一号,显示编号与重算结果不再相等。修复顺序:先把字面题注转成域(克隆同家族既有题注段、改域结果文本、书签去重),再新增该家族的 SEQ 题注;新题注域结果文本必须等于其文档序。验收:按文档序列出该家族全部题注,SEQ 域计数 == 题注计数,且显示数字恰为 1..N。

## 图片换血与纵横比同步

按内容定位图片部件(题注前一段的 a:blip → r:embed → related_parts)后,`part._blob = new_bytes` 换字节;新图纵横比不同时必须同步两处:`wp:extent` 与 pic 内部 `a:ext` 都要改 cx 保持原显示宽度、cy = cx × 新高/新宽(PNG 尺寸从 IHDR 读:bytes[16:24] 两个大端 uint32)。只改一处会在 Word 里拉伸变形。换完 md5 比对 media 部件 == 源文件并目检渲染。

## 附图编号

附图是独立的 `SEQ 附图 \* ARABIC` 域家族,与 `SEQ 图` 互不相干;新增附图
题注克隆现有附图题注的域结构,手工把域结果数字改成文档序即可。校验:
按文档序列题注,`SEQ 图`/`SEQ 附图` 计数分别等于各自题注数。

## 名称统一扫描的样本名保护

全文改名(如 TLSC→TLSCS)用带负向断言的正则 `TLSC(?![S0-9])`:既跳过已是
TLSCS 的词,又保护样本名 TLSC2;先小范围试跑列出命中上下文再全量执行。
引文域 instrText(内含英文标题)不是 w:t,天然不被扫描波及。

## 方法瘦身与域共存

结果章压缩方法细节(工具参数、阈值管线内部机制)时,引文域所在的锚点不动:
把「工具+引文」保留为一个短句,删的是域之间的叙述跨度(POPAF/GERMQ 级细节
压成「胚系变异经配对基因型与品系资源双重剔除」),cite 锚位序不变。
配套的行文口径:结果章承载设计与判断,方法细节一句带过;验证性证据(附图级)
用短句陈述,每句一个证据点+一个附图引,不展开过程描述。
