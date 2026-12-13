# 细胞通讯链 × 基因集链联合假说筛查

适用:`function/cell_communication/<tissue>/<counter>/<comparison>/`(LIANA 链)
联合 `function/go_kegg/<counter>/<mode>/<tissue>/set_locus_chain/<comparison>/_overview/`
(每基因集一份 summary.tsv:cell_type × contrast 的 ora up/down padj、GSEA nes/padj、
group/trajectory 分型)回答"两者结合能发现什么假说"。

## 证据单位与门槛

1. 通讯侧证据单位 = judge_table 行且 binom_padj < 0.05(verdict =
   concordant_edges_enriched):leader→follower 对的显著 LR 边中,
   sign(delta_magnitude) 与 follower 该对比 NES 同号的一致率对 p=0.5 的二项检验。
   单条 LR 边永远不是证据(数百条显著边里方向一致本就常见)。
2. 基因集侧证据单位 = 同一 (set, cell_type) 在两个对比均 GSEA padj<0.05 且 NES 反号
   (可回折 / sustained 按 group 列分型)。只把双显著对写进结论。
3. 两侧方向必须互证:LR 边 delta 方向(配体端)与 follower NES 方向的组合要能讲成
   一条链;讲不通就降级为"伴随",不硬凑传播。

## 假象排查(先做再解读)

- **单样本细胞类型 = 组成假象。** 解读任何大 |delta_magnitude|(>4 级)前,查
  `diff/pseudobulk/<tissue>/<counter>/pseudobulk_counts_gene/<tissue>_<CellType>_counts.csv`
  的每样本 n_cells:只出现在 1 个样本的细胞类型,其 LR delta 在三组链里呈精确镜像
  (对照 vs 缺失 = +X,缺失 vs 恢复 = −X),是"有/无细胞"不是信号;排除并在文中说明。
  一致性旁证:基因集链的细胞类型集合通常恰是三样本齐全的那批,两棵树互校。
- **列名 token 互含。** 对比列后缀形如 `delta_magnitude::<ref>_vs_<treat>`,相邻两对比
  的 token 常互为子串(如 都含 "ovariectomy_middle_age_vs");按完整 token 精确匹配选列,
  按子串选列会把两列混成一列、dA==dB 的假象。
- **跨树细胞类型命名形态不一致**(set_locus summary.tsv 用下划线 `Stromal_fibroblast`,
  lr_chain/counts 用空格 `Stromal fibroblast`):任何合并/过滤前统一 normalize,
  否则过滤静默匹配 0 行、图画出全 0 柱还过肉眼审查。
- **伪重复语义。** `pseudobulk.py --n-pseudo-reps 3` 把单供体细胞随机三等分为 3 个
  伪重复;每样本细胞总数 = 三个 rep n_cells 之和,计数轴必须写
  "sum of 3 pseudo-replicates",单 rep 值不是样本细胞数。

## 表述边界(随结论引用)

- 单供体/组:只有效应量 + 样本内置换显著性;"回折"= 两步方向相反,
  第二步基线是扰动组,不能写"恢复到正常水平"。
- LIANA 输出是潜在通讯(共表达 + 特异性,ConnectomeDB 人源同源推断),无空间/蛋白证据;
  judge_table 判据 3(配体→靶基因归因,NicheNet)与判据 4(共同上游)多为 pending,
  补齐前不得写"传播/因果"。
- 基因集只写"特征基因集位移",不写"通路/程序激活"。
- top 边常见为 ECM/整合素、警报素/铁蛋白类(HMGB1、COL1A2、IGF2、FTH1/FTL、SLPI),
  同一条胶原-整合素边会同时成为多个免疫集 judge 对的 top edge——这是共同上游驱动的
  线索,不是多条独立通路的证据。
