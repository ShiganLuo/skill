# 链响应模式总览图(单基因集跨细胞类型汇总)

## 模式分类规则(两层,方法全文见 modules/function/pseudobulk_go/README.md)

判型指标分工:NES 定轨迹方向、GSEA padj 定置信、ORA padj 定双向与支持面。

| 组(图例英文名) | 判据 |
|---|---|
| Reversible | 两步 NES 符号相反(up→down 回补 rescue / down→up 恢复 recovery) |
| Sustained up-regulation | 两步 NES 均正 |
| Sustained down-regulation | 两步 NES 均负("富集分数逐步下调"硬条件) |
| Bidirectional dysregulation | 任一对比 ORA 双向显著且强度相当(优先判定) |

单步响应性质六类(coherent_up/coherent_down/bidirectional|mixed/
local_up|local_down/shifted_up|shifted_down/none)与 conflict 标记写进
summary.tsv 列。旧 ORA 主导方向判型已废弃(尾部散布时误读轨迹,曾把
Glandular(EMT)错判持续下调)。组名用英文;图例只渲染数据中实际
出现的类别/条目(组别、实心/空心、红蓝灰同理),不画空图例项。

## 两种版式(用户会要求"都画一下"对比)

1. **分组注释矩阵**(单面板):行 = 细胞类型按模式分组(左侧色带+
   组名),列 = 每对比 3 子列(ORA up / ORA down / GSEA);格内印
   k/K+padj、GSEA 格加 NES;红=上调、蓝=下调、浅灰=ns,深浅=
   -log10(padj)。信息最全、便于逐格引用。
2. **NES 斜率图 + ORA 矩阵**(上下栏):上栏每细胞一条线连两对比的
   NES(空心点=GSEA ns),右侧标签按最小间距推挤+引线;下栏 4 列
   ORA padj 矩阵。回补"翻转"叙事直观。

通用图面要求:图例必须是样本条目(实心/空心=padj 阈值、红蓝灰=方向
与显著性、线色=分组),不做绘图区文本注释;对比名写全称
(control vs experimental 顺序);分类/统计口径写进同目录 README。

## 交付布局

`<comparison>/_overview/<SET>/`:仅 nes_slope_matrix.*(png+pdf)与
summary.tsv(细胞 x 对比长表)、README.md(口径+分类规则)。分组注释
矩阵(pattern_matrix)已按用户要求删除,不再产出。产图脚本是流程规则
`function_pseudobulk_set_locus_overview`(bin/overview_patterns.py),
回执 .sh 随产出;对比 x 轴标签三行显示(对照\nvs\n实验)防长名遮挡。
