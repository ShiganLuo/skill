# cross_cell_NES_overview 图面规格(用户审定)

一张图 = 一个 (对比 × 基因集);左 ORA 热图(细胞 × up/down)+ 右 GSEA NES 棒棒糖,底部共享图例。

## 元素规格

- 标题 = 基因集官方名(居中)。本图型例外于"正式图无标题"约定:一张图只服务一个集,集合名需自证。
- 行 = 过行门控的细胞(ORA up 或 down 至少一侧 padj < 0.05);行序按 NES 降序。
- ORA 热图格:显著 = 实色块(up 红 #C44E52 / down 蓝 #4C72B0),块内白字印 padj;
  不显著 = 灰块 #D0D0D0,印 `padj = …\nns`。ORA padj、GSEA padj、NES 三个统计量必须全部可读
  (GSEA padj 由端点实心/空心承担)。
- GSEA NES 端点:实心圆 = GSEA padj < 0.05,空心圆 = 不显著;x 轴注释携带方向语义
  (control vs experimental 口径,如 `NES (positive = up in middle age)`)。
- 底部共享图例 5 项:ORA up 显著、ORA down 显著、ORA 不显著(灰、ns)、GSEA 显著(实心)、GSEA 不显著(空心)。
- 无元素重叠/出界;验收用 matplotlib 像素扫描 + 文本包围盒计数,vision 只做定性复核。

## 产物纪律

- 0 显著细胞的组合不产图也不产标记文件,原因留档在 cross_cell_index.tsv 索引行(product/reason/n_drawn)。
- 溯源表 cross_cell_NES_overview.tsv 与图同目录;结果目录除图外必须留统计表。
- 对比标签/轴注释用全称(如 middle age、ovariectomy),不写生物学状态缩写;统计术语 NES/padj/log2FC 可保留。
