---
name: scrnaseq-cluster-cleanup-adjudication
description: Use when cleaning stray cells from scRNA-seq clusters.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [bioinformatics, scrnaseq, cluster-qc, annotation]
    related_skills: [scrnaseq-annotation-audit, scrnaseq-post-clustering-qc, scrnaseq-hypothesis-verification]
---

# scRNA-seq 簇内异源/脱群细胞清理裁决

## When to Use
UMAP/簇图出现异源细胞嵌入他群、散点悬空、leiden 编号与位置分离,或用户点名某 marker 图/cluster ref 子图有"一样的毛病"时;也用于清理后的图件重出与决策记录归档。

## 流程(一次清理任务的标准顺序)
1. **定范围**:按 cell_type 取该细胞的**全部簇**(家族,如 Arterial endothelial = C3/C17/C21/C32),不是用户点名的单个簇——散点常挂在家族其它簇标签下,只查被点名的那个必漏。镜像方向同样扫:A 落 B 地盘查完,再扫 B 落 A 地盘(用户会在另一张 marker 图上看到)。
2. **找散点**:对家族每个簇的自家细胞做 UMAP 0.3 连通块(scipy connected_components),主块之外的块/对/单点 = 散点(d_own>1.0 只抓深嵌与孤岛,会漏掉成对和边缘小组;0.3 连通块才是散点主检法)。勿把 kNN 异群计数当散点数——类型连续体(内皮各亚型等)的边界交界会把数百个边界细胞虚报成散点;散点 = 与本簇主块脱开,不是多数票异群。
3. **宿主判定**:散点的 kNN 多数票簇 = 所落簇。宿主是本簇自己 = 簇内紧密子团(非落入他群问题),留;宿主与本簇同 cell_type **字符串** = 同型边界,不动、只报告;**同谱系不同标签的亚型**(Fast II/Mature/Slow I 肌纤维、Arterial/General capillary/Aerocyte 内皮等)算"其他细胞地盘",照常进判据——勿自行放宽成同型边界。
4. **证据与处置**:按下方判据/用户判例(判别基因双分;先改标签后删除)。
5. **交付**:刷图重出 + README/decision_log 归档,按簇编号汇报。

## 判据
- d_own = 到同 leiden 簇最近细胞的距离;d_oth = 到异簇最近细胞的距离(UMAP 坐标,cKDTree)。
- d_own > 1.0 = 脱群:要么孤岛(周围空白),要么深嵌异群中心(d_oth≤0.15)。用户认可的口径是逐细胞比较 d_own 与 d_oth,不要靠目测标注(会被纠"标注过多")。
- DBSCAN 块审计(eps=0.7,min_samples=10)漏检<10细胞的散点,必须补 d_own 扫描(深嵌/孤岛)加 0.3 连通块扫描(散点)才叫干净。
- 升级顺序:先做宿主程序测试再判"真细胞位移"——细胞自身若带所嵌邻群的谱系程序且达该簇核水平,就是双细胞/碎片(删除类),不进待拍板队列;只有宿主程序缺失、自身谱系程序真实的单细胞才交用户裁决。

## 用户判例(按此处置,勿自创口径)
- 碎片/双细胞:两套谱系程序都达各自簇核水平 → 删。单基因 1.5-2.5× ambient 不算一套程序。测双程序必查宿主谱系(NK/内皮等,按所嵌区域取),异源细胞常拼着宿主同型,漏测会把双细胞误判成"真细胞位移"交用户。
- 应激/伪细胞:top 基因全是 IEG(Fos/Egr1/Jun/Klf9/Zfp36)或线粒体/TE,无谱系程序 → 删。
- 错标细胞:表达与所嵌邻群谱系一致 → 修改标签(kNN=10 多数票归位,leiden/cell_type/llm_label 三列同步),不删。
- 真细胞不删(如 ambient 梯度整体位移的细胞群)。
- 表达真实但摆位脱群的单个真细胞(用户定谳):**真身份 → 删;实为所落簇身份 → 修改标签**。判别基因用 rank_genes_groups 两簇 top30 差集现算双分,差集前先剔除核糖体/线粒体/TE/随机名基因(sweep_foreign_scatter.py 已内置)——否则 top30 全是核糖体的簇会假阳性;剔除后仍退化才回退人工 panel 证据。处置三档:**能改的改,不确定的留到最后决策**——分差 ≥0.3 且高分 ≥1.0 为明确项,当场执行;打平/双弱归 pending 清单交用户批量裁决,勿自行走删除分支。

- 向用户汇报图上问题直接报**簇编号**(如“C21 唯一脱群孤点在 C26 与 C7/C22 之间的空隙”),不要只给行号/坐标让用户多图对照;单细胞点在整图上仅一像素,标注图(菱形/编号)是可靠定位。各 marker panel 的 cluster ref 配色独立(C10 紫/C11 红 vs C21 紫),跨图不要照搬颜色。
- 待决清单/决策表必须**人类可读的白话**,不是仪器输出加密度:每细胞一行说清"它是谁、坐进谁的群、图上位置(簇编号+大意)、判别结论(如'两边都像的过渡细胞,所在群略强')";删/改标签/留三个选项的效果在开头统一解释一次,行内只写倾向;按散落方向分组,让用户能整批回复(如"A 改标签、B 删")。行号/双分数值放 TSV,聊天里最多作附注——用户要"详细"指人能读懂,不是分数对。

## 证据协议(逐细胞,先给表再行动)
每细胞报:UMAP 坐标 + 标签 + barcode 三件套(行号只作临时附注——删除会移位,用户拿行号对不上细胞)+ top10 基因(raw 行)+ 谱系 panel 各基因值 + 与所在簇核均值对照 + nnz vs 全库分位。ambient 对照=该基因在宿主簇的均值。
邻域构成按多半径报(0.3/1.0/2.5 各簇计数 + 最近 6 个簇质心距离),不要只报 kNN 多数票一个标签——宿主区域常是多簇混布的连续区,"落在 X 区"说窄了会被纠。

## 工具与操作
- 脚本在 `Intestine/cluster_identity_audit/scripts/`(可复用到其它组织,--h5ad 指定目标):sweep_foreign_scatter.py(全簇体检主入口:0.3 连通块 + 宿主判定 + 退化基因过滤双分,输出 relabel/delete/pending 三档名单与 sweep_foreign_scatter.tsv)、island_classifier.py(d_own/d_oth 分类出表)、delete_islands.py --idx 名单删、relabel_embedded_cells.py --idx 名单改标签、deleted_cells_map.py(已删细胞原坐标核对图)、refresh_annotation_outputs.py 刷全套图+重算 rank_genes_groups。
- 顺序:先改标签后删除;执行历史名单前先按 UMAP 坐标重定位行号(见坑);每次工具调用一个 uns 溯源 key,同轮多次调用不可复用 key(见坑);删完刷图再交付。
- 运行:`apptainer exec --bind /data/16T /data/16T/Database/env/scanpy/scanpy.sif python <script>`。
- 数据布局:`/data/16T/luosg/output/luancao_mouse/scRNAseq/common/5_combine_h5ad/{Lung,Intestine}/`,h5ad 同目录、报告 `<Tissue>_scTE_auto_reports/`。

## 坑
- h5ad_annot_io.GeneSpace 只有 values(gene);无 matrix()/nnz()。nnz 从 raw CSR 的 indptr 差分。
- h5ad 的 obs/_index 与 raw/var 的 'gene_barcode' 是 masked-string group,取名字要 [...]['values'][:],直接切片报 TypeError;raw 有 79,195 行基因(含 TE)。
- uns 里存混合类型列表会 write_h5ad 报 ValueError: setting an array element with a sequence — 溯源信息一律 json.dumps 成字符串存。
- vision 首轮对图上小散点常漏检(会报"无异常")。图面缺陷核查必须二轮定点提问(有无孤立异色点/团内异色混入/边缘挂点),两轮一致才算核实。vision 读颜色/簇编号常错——marker panel 的 cluster ref 是最后一张子图,先按图像尺寸裁出该子图再看;对图下结论前用坐标扫描核实,图面描述只作线索。
- 标记基因阈值别放宽:Cd79b/Cd74/Lyz2 等在异源细胞里有 ambient(1.0-1.5),单基因达 1.5 不算该谱系;判别基因集用 rank_genes_groups 两簇 top30 交集求差集现算。
- delete_islands.py/relabel_embedded_cells.py 的 --provenance-key 是整体替换语义:同一 key 跑第二次会覆盖第一次的 uns 记录。一个事件一个 key;若已覆盖,用 json.dumps 合并补写 uns。--backup-suffix 复用时第二次不新建备份(只在不存在时复制),备份点=该后缀首次动作前状态。
- 删除后行号移位,跨命令重定位目标细胞用 UMAP 坐标最近邻(idx=argmin(norm(um-target)))找回当前行号,别拿旧表行号直接 --idx。