# 图解 SVG 绘制与视觉校验（bio/机制图解）

给 Obsidian 笔记画机制图解（代谢通路、电子传递链、循环图、流程图）时的可复用配方。
核心铁律：**渲染后必须用 vision 目视检查元素重叠**，像素计数查不出重叠。

## 流程

1. `write_file` 手写 SVG（**根元素带固有宽高** `viewBox="0 0 W H" width="W" height="H"`——
   只写 viewBox 时 Obsidian 渲染成默认小块；`font-family` 带 CJK 回退
   `'Noto Sans CJK SC','WenQuanYi Zen Hei',sans-serif`，否则中文渲染成方块）。
2. `execute_code` 里 `cairosvg.svg2png(url=svg, write_to=png, output_width=W)` 渲染。
3. `vision_analyze(image_url=png, question="…哪里元素重叠/文字压方框/箭头穿标签？逐个指出位置")`
   ——**专门问重叠**，别只问"好不好看"。
4. 按 vision 指出的坐标逐个改 SVG → 重渲染 → 复看，直到 vision 确认干净。
5. 移入当前笔记的 `<笔记名>_Attachments/`，正文用 `![[文件名.svg]]` 引用。

## 常见重叠与解法（2026-11 实测踩过）

- **并排标签横向相撞**（如两个底物标签同一 y 相邻）→ 错开放不同行（y 拉开）。
- **装饰性文字压住组件**（如"电化学梯度"横跨压住载体圆圈/复合体）→ 挪到画布空白区
  （右上/角落），或直接删掉（很多装饰标签信息已被别处承载）。
- **标注/阻断箭头伸进方框内压字**（抑制剂箭头指进复合体盒、盖住酶名）→ 把阻断点
  对准**两个组件之间的连接箭头/间隙**（x 落在盒子之间的空档），下方标注框与阻断点
  垂直对齐；箭头走独立通道，别斜穿方框。
- **文字溢出方框**（长酶名比盒子宽）→ 拆两行，或加宽盒子/加 viewBox。
- **圆形循环图**：节点标签放圆外半径，产出标签放圆外更远、按方位分散；弧线箭头用
  `A`（arc）命令，别用直线斜穿。
- **绕枢轴扇形元素组的 rotate 符号陷阱**（2026-11 植物器官.md 茎的生长方式.svg，用户报
  "文字与图片重合"）：SVG y 轴向下，`rotate(θ)` 方向与平面几何直觉相反——莲座叶绕基部
  用 `rotate(-180…0)` 展开，扇面实际翻到**下方**，叶尖垂过地表刻线压住下方说明文字。
  判定：相对枢轴 (-r, 0) 的点旋转 θ 后 y′ = -r·sinθ，要扇面**向上**（y′<0）须 sinθ>0，
  即 θ∈(0°,180°)（如 180/210/240/300/330/360，中央留 V 口给茎/轴穿出）。修用户报的
  既有图重叠：先渲染 + 几何包围盒**复现出重叠点**再动手，只动涉事元素组，修后
  几何 + vision 双复检。

## 布局经验值

- **补图进既有图系先复刻风格**：给已有配图的笔记补图时，先 read 一张同族 SVG 提取约定
  （画布宽、调色板、地表线/刻线画法、名称 15px 粗体 + 说明 12.5px 灰的标签层级），
  新图保持同一视觉家族（2026-11 植物器官.md 补根的类型.svg，照地下变态茎.svg 约定零返工）。

- **画布宽 ≈ Obsidian 栏宽（~900）优先于"宁大勿挤"**：实际显示字号 ≈ 字号 × 栏宽 ÷ 画布宽，
  1200+ 宽画布上的 9px 字缩到栏宽只剩 6px（2026-11 用户纠偏"不是很容易看出细节"）。
  要挤就纵向加行高、拆多行，别横向摊大。机制大图确需宽画布时字号 ≥12px。
- 留够标签行距（行间 ≥20px）；节点盒之间横向留 ≥30px 空档，供连接箭头和阻断标记落脚。
- 顶部标题 + 副标题占 y=30/52，主内容 y≥100，底部总结框 y≥460，避免和正文打架。

## 结构图解（域框式元件图）布局配方（2026-11 转座子 class DNA 结构实测）

"XX 的结构图解"= 分子结构/机制框图（域框+标注），不是统计图。每行一个对象：

- 三段式行布局（行高 ~170px）：行首 = 名称 18px 粗体 + 自主性/类型 pill + 右对齐"例：…"；
  中带 = 基因组细灰线 + 彩色域框序列（盒高 40、盒内标签 13px）+ 紫色 TSD/末端标记框；
  行尾 = 说明文字 2 行 13px **放结构图正下方**（x=左边距起整行），别塞右侧窄栏。
- **域框宽度自适应（文字宽必须实测，禁用估宽系数）**：`w = max(盒内各行文字宽) + 28`，
  文字宽用 PIL 对**真实渲染字体**实测：`fc-match -f '%{file}' "Noto Sans CJK SC"` 取字体文件
  （本机是 NotoSansCJK-Regular.ttc），`ImageFont.truetype(path, fs).getlength(s)`。
  估宽系数（CJK≈fs、ASCII≈0.55fs）会翻车：`·`（U+00B7）在 Noto Sans CJK 里是**全宽**，
  拉丁大写字母也比 0.55em 宽——`PR·RT·RH·IN` 这类标签按估算定宽就溢出盒外
  （2026-11 用户纠偏"文字超出框外了"，估算 78.6px 实测 96px+）。逐框累加 + 8px 间隙；
  两行标签排盒内 17/33 基线。
- 配色按语义分（启动子/UTR、蛋白编码、末端重复、poly(A)、TSD、重复区），顶部图例一行，
  同色同含义贯穿全图；缺记录画「—」占位保行序对齐。
- 结构指纹类标注（如 poly(A)+TSD）在底部注释行统一解释一次，不在每行重复。

## Obsidian 显示与居中（2026-11 实测）

- **固有宽高**：SVG 根元素必须 `width=` `height=`（见流程第 1 步），否则 `<img>` 渲染成
  ~300px 默认小块——"图不居中、看不清细节"的根因就是它，字号再大也白搭。
- **嵌入图居中**：Obsidian 默认左对齐。vault 级 CSS snippet 一次修好：
  `.obsidian/snippets/center-images.css` 写入：
  ```css
  .markdown-preview-view .image-embed img,
  .markdown-preview-view img,
  .markdown-rendered img {
    display: block;
    margin-left: auto;
    margin-right: auto;
  }
  .markdown-source-view .image-embed { text-align: center; }
  .markdown-source-view .image-embed img {
    display: block; margin-left: auto; margin-right: auto;
  }
  ```
  并在 `.obsidian/appearance.json` 加 `"enabledCssSnippets": ["center-images"]`
  （vault 根的 `.obsidian/`，两处都要改）。Obsidian 开着时可能要重启才生效；
  用户界面里 设置→外观→CSS代码片段 应显示已开启。

## 重叠的确定性检测（几何包围盒,先跑这个）

vision 之外再跑一道**程序化碰撞检测**,便宜、确定性、可重复:解析 SVG 里所有 `<text>`
（文字宽用 PIL 对真实字体实测——同上节,估宽系数会漏 `·`/拉丁宽字符,
`text-anchor="middle"` 时 x 左移半宽,"end" 时左移全宽）与**所有图形**（不止 `<rect>`:
`<ellipse>`、`<line>`、`<path>` 外包盒都要,2026-11 实案 text-text 检测查不出叶尖压说明
文字,是 text-vs-旋转椭圆才复现）,两两做包围盒相交测试(text-over-bar、text-over-text、
面板越界)。旋转椭圆半轴:`hx=√((rx·cosθ)²+(ry·sinθ)²)`、`hy=√((rx·sinθ)²+(ry·cosθ)²)`
（θ 为绕自身中心的 rotate 角）;线段取两端点 min/max 外扩 stroke-width/2。示意:

```python
from PIL import ImageFont
_F = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"  # fc-match -f '%{file}' "Noto Sans CJK SC"
def text_w(s, fs): return ImageFont.truetype(_F, fs).getlength(s)  # 实测,别用估算
# bbox = (x1, y-fs*0.82, x1+w, y+fs*0.22); overlap = not (a2<=b0 or b2<=a0 or a3<=b1 or b3<=a1)
```

0 碰撞 + vision 确认 = 双保险。注意几何检测**抓不到线-字相交**（箭头穿标签）,
所以不能只跑它就交付。

## vision 不可用时的兜底

`vision_analyze` 随会话模型时可用时不可用（有会话报错只收 text）。兜底:读
`~/.hermes/.env` 的 `GLM_API_KEY`（另有 `GLM_BASE_URL`）,POST
`{base}/chat/completions`,model `glm-4.5v`,`image_url` 传
`data:image/png;base64,...`,问题同样**专门问重叠**（2026-11 实测逐行核查有效）。

## 数据对比图（多面板小倍数）布局配方（2026-11 三物种转座子 class 对比实测）

- N 面板并排,**行序跨面板对齐**（同一类别固定行位）,缺记录的行画「—」占位——横扫一眼
  就能对比;别各面板各排各的序。
- **统一标尺**:柱长=量值,全部面板共用一个最大标尺（如 0–700 Mb）,否则面板间不可比。
- 同类同色跨面板一致;每行标注格式统一（如 `总长 · 拷贝数 · fam 数`）。
- 每面板顶:名称粗体 + 1–2 行灰色统计摘要;画布底部一行注释收「?」后缀/占位符含义。
- 每行三段式:类别标签左（x=px）、柱条中（px+90 起、高 14）、标注放柱条**下方** 33px
  （不与柱条同行,防长标注压柱）;行高 ≥46px。

## 化学式/数学上下标与多 tspan 锚点（2026-11 TCA 循环实测）

- **上下标字形**：tspan 里放**基础字形**（₂→"2"），`font-size≈0.66em` + `dy="3.2"`
  （上标 dy 取负）。别用 Unicode 下标字形（₂）再叠 tspan 缩放——那是"下标再下标"，
  观感又小又沉（用户："化学符号很奇怪，不能用 latex 公式展示吗"）。嵌入 SVG 里
  MathJax 不生效，tspan 排版就是 LaTeX 等效效果；正文文字的化学式才用 `$\ce{CO2}$`
  （Obsidian 自带 mhchem）。
- **dy 累积语义**：tspan 的 dy 相对当前基线**累加**——下标段之后的所有文字必须
  `dy="-3.2"` 归位。稳妥写法：整串拆段，每段都包 `<tspan dy=…>`，普通段显式给 0/复位值。
- **cairosvg 锚点失真（实测 bug）**：多 tspan 的 `<text text-anchor="middle">` 在
  cairosvg 里锚点**只按首段宽度算**，后续段整体右漂（页脚漂到画布右缘 x=956）。
  解法：居中一律手动——PIL 实测整串宽度（下标段按 0.66em 量基础字形）后以
  `anchor="start"` 放 `x - w/2`，渲染器无关，cairosvg 校验才对 Chromium(Obsidian) 有代表性。
  验证技巧：1:1 渲染后像素包围盒**左右留白应对称**（本案 148/150 才算过）。

## 校验补充

- XML 合法性：`xml.dom.minidom.parseString(svg)` 先验一遍，别渲染才发现标签没闭合。
- 三区域非白像素抽查（上/中/下带）确认都画上了内容、无边缘裁切（`output_width` 后
  逐行扫非白像素，边缘行应为 0）。
- **像素环带溢出检测**（盒内标签出框这类，vision 也可能放过）：渲染成 1:1
  （`output_width=W`）后，对每个带标签的盒扫描边界外 5px 环带里的"近黑文字像素"
  （判据 r、g、b 均 <100——彩色描边不会误触发），左右上下四带都查，>0 即溢出。
  2026-11 实测：估宽盒的 `PR·RT·RH·IN` 溢出最终靠这道检测 + 用户肉眼发现。
- 但**这些都替代不了 vision 目视**——像素有内容 ≠ 没重叠。
