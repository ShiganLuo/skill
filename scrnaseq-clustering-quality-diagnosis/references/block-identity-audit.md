# 块级身份审计:leiden 编号与 UMAP 位置分离

检测"一个 leiden 簇的细胞在 UMAP 上分成互不相连的块、且有块坐在其它簇地盘里"
(异源混入/误标,或同型块被合并盆地/ambient 桥掰到别处),逐块给出身份证据与
判定。只排查不改动数据;处理建议按 `modules/scanpy/README.md` §2.1 的两条路
(k×resolution 纯度平台重聚 / kNN 多数票改归),动数据前须用户裁定。

## 复用的仓库工具(勿另写探针)

- `src/scRNAseq/scripts/python/utils/cluster_identity_adjudication.py` —
  `cluster_blocks()`(DBSCAN 分块)、`outside_knn_vote()`(块外 kNN 多数票),
  语义与 audit 模式一致。
- `src/scRNAseq/scripts/python/utils/h5ad_annot_io.py` — `GeneSpace`(raw 层
  log1p CP10k,已归一不再变换)、`read_obs`/`read_umap`。
- 基因集:`<reports>/table/audit_report.json` 末轮 `annotations[].key_markers`
  按 cell_type 并集(与 Muscle 裁决脚本同口径);实际使用的集合落盘
  `marker_sets_used.json` 供审。绝不硬编码组织 marker 面板。

## 步骤

1. **坐标层溯源先行**(见下节),决定审哪几个坐标状态。
2. **块划分**:每簇自己的 UMAP 坐标上 DBSCAN(eps=0.7, min_samples=10,
   工具默认),最大连通块 = core,其余进审查;eps 0.5/1.0 各记一次块数作
   敏感性;DBSCAN 噪声散点单列计数、不算块。eps=1.0 就消失的块是弱几何
   (桥被截断型),报告里注明。
3. **三线证据**:
   - `own_ratio` = GeneSpace `set_score(mode="mean_log")` 块均值 ÷ core 均值。
     只做同集内比较;mean_log 跨集比大小无效(基线表达量主导)。
   - 跨集判定 = `clipped_z` 块级均值取首位类型 z1,置信度记 `z1 − z_own`
     (z_own = 本型自己的 clipped_z)。
   - 块外 kNN 多数票(邻居不属于本簇的部分取多数簇)。
4. **判定**(三证据同向才判异源;判不动就 MIXED,不入结论):

   | verdict | 条件 |
   |---|---|
   | FOREIGN | own_ratio < 0.6 且 z1 ∉ {本型, 姐妹型} 且 (z1 − z_own) ≥ 0.15 且 票型与 z1 同向(允许姐妹型) |
   | SPLIT_SAME_ID | own_ratio ≥ 0.6 且不满足上述异源判定 |
   | MIXED | 其余(比值低但首位仍是本型;或比值与跨集证据冲突) |

   阈值 0.6/0.15 沿用 Muscle 裁决脚本(own-marker 低于核 0.6 倍 = 身份崩塌,
   跨型差 ≥0.15 才置信)。
5. **姐妹型配置**(共享基因程序使 z 分分不开,姐妹型之间不互判异源):按组织
   列互换对,如 Lung 内皮五型 / mural 两型 / 淋巴三型 / 髓系四型;Intestine
   T 两型 / 肠上皮祖细胞三型。配置写进报告口径一节。
6. **交付布局**(`<tissue>/cluster_identity_audit/`,脚本进 scripts/ 子目录):
   README.md(口径定义 + 阈值 + 姐妹型 + 逐块结论 + 复现命令)、
   `cluster_geometry.tsv`(全簇几何:块数含 eps 敏感性、半径 p50/p90、
   kmeans 二分块距、最近异簇)、`block_audit.tsv`(逐块证据)、
   `marker_sets_used.json`、`audit_summary.json`、`umap_block_overview.png`、
   历史坐标态的同名 `pre*_*` 文件。

## 判定规则的两个坑(会把真异源块错降级成 MIXED)

- **置信度对本型算,不对第二名算**:用 `z1 − z_own`,不要用 top1−top2——
  top2 可能是无关类型,top1−top2 会高估或低估置信度。
- **票型同向允许姐妹型**:z1 是 Classical monocyte 而票投 Alveolar
  macrophage 是同向(同为髓系),不是分歧;要求严格相等会把两线其实一致的
  异源块判成 MIXED。

## 冲突证据 = MIXED;ambient 桥只是待验假设

own_ratio ≥ 0.6 但跨集被外来型压倒(z1−z_own 大)→ 判 MIXED 并在报告写明
"ambient 桥":组织裂解释放的高丰度转录本(如胰腺消化酶 ambient)会把细胞的
位置拖进对方 UMAP 地盘,而自身身份完整;反向也成立(对方整块转录本出现在本方液滴)。但这只是待验假设:必须逐基因核对外来基因的量级——在本簇核只有 ambient 基线才是桥;若达到对方核的表达水平,则是组织碎片/双细胞(两套完整程序同落一批细胞),处置完全不同(通常删除),判读配方见 scrnaseq-annotation-audit 的 references/cluster-identity-block-audit.md 证据节。此时不要判 FOREIGN,也不要判 SPLIT_SAME_ID;碎片块常双向出现(本方细胞坐对方地盘 + 对方细胞坐本方地盘),结案前把镜像块一并排查。

## 坐标层溯源先行

h5ad `uns` 可能带展示层手术:`umap_layout_adjust`(tanh/blob 把某些标签群
挪位/合块)、`obsm["*_pre_*"]`(重嵌入前坐标)、旁路备份 h5ad(`.bak*`)。
变形过的坐标恰好会把要找的分离块挪走或藏掉。规则:

- 先读 `uns` 键、报告目录的处理记录(如 umap_reembed_note / layout 调整
  README),再决定审计哪些坐标态;当前态 + 变形前态各排一遍。
- 报告写明实际审计的文件与坐标键:组织级 h5ad 路径可能是指向 decont 对象的
  符号链接,resolve 后记录。
- 引用"分离/连续"几何事实时以未变形坐标(pre*)为准,图面以当前坐标为准。

## 单细胞级脱群/孤岛排查(d_own vs d_oth 判据)

块级审计只抓成块的异源;散在的单细胞分离要另一套判据。对每个细胞在 UMAP
坐标上算两个距离(cKDTree):

- `d_own` = 到同 leiden 簇最近细胞的距离(到本群)
- `d_oth` = 到不同 leiden 簇最近细胞的距离(到最近他群)

| 判定 | 条件 | 处置 |
|---|---|---|
| 脱群孤岛 | d_own > 1.0(与本群脱开) | 进入处置裁决(下表) |
| 误入他群区 | d_oth < d_own 且 d_oth ≤ 0.5 | 同型边界点居多,报告列名即可 |
| 本群边缘尾 | d_own < d_oth | 不是孤岛,不动、不标注 |

**只用最近邻距离(d_nn)扫描会两头出错**:深嵌在其它簇地盘里的错标细胞
周围邻居密集、d_nn 很小,扫描漏掉;而变形簇(合块/blob 手术)的构造性
散边全是 d_nn 偏大的边缘真细胞,一标一屏。判孤岛必须看 d_own——本群
脱开与否只由同簇距离决定。两个脱群细胞可以互为唯一近邻(d_oth 0.3 左右),
几何上不满足"双距离都大",按 d_own>1.0 才抓得全;同位置的多细胞孤岛
按距离(如 0.6)归组成一个编号。

### 脱群细胞处置三分(逐细胞证据后落表)

| 定性 | 证据 | 处置 |
|---|---|---|
| 双细胞/组织碎片 | 两套(及以上)细胞程序都在各自核水平 | 删 |
| 标签错的真细胞 | 单一程序、坐在某群地盘内、与邻居同型 | 改标签归位:kNN 多数票(UMAP k=10)归入所在簇,leiden/cell_type/llm_label 三列同步,不删细胞(块级改归配方见 scrnaseq-annotation-audit 的 cluster-identity-block-audit.md) |
| 摆位异常的真细胞 | 表达真实但离主群极端远(如 d_own 数倍于全库 p999) | 位置异常本身就是缺陷判据,删;用户明确"离主群太远"时照删,备份可回退,报告写明"表达真实、摆位异常" |

删还是改标签问用户时给这个三分表,不要把"表达是真细胞"当作保留理由
去对抗用户对摆位的裁决。

### 执行删除的两个坑

- **判据命中数可能大于用户点头的范围**:按判据(如 d_own>1.0)跑删除前先
  全量列出命中细胞(坐标/标签/表达)给用户过目,或用显式 --idx 限定名单
  再执行;判据扫出的候选集 ≠ 用户批准的删除集。
- **adata.uns 存混合类型列表写盘必炸**:异构列表/tuple(int、str、嵌套
  [x,y])写 uns 报 "setting an array element with a sequence";且
  `write_h5ad` 中途失败会留下能打开但内容不完整的文件。用 json.dumps
  存字符串;任何写盘失败后先核验目标文件(obs/obsm/raw 行数一致)、
  必要时从备份恢复再重跑,不要在可能损坏的文件上继续。

## continuity_check 报 0 不等于没有分离

流水线 `_check_cluster_continuity`(一维投影最大空隙法)对小块(十几细胞)和
"坐在邻居群内但沿任一投影轴无空隙"的块不敏感,双组织实测 0 报而块级审计
各查出 4–6 块。它只做粗检;块级审计是细检,两套互补,报告里交代分工。

## 图件

UMAP 总览:全细胞浅灰打底,待审块用判定色标出;点位标注用**编号点(白字)
+ 图下键值行**,不要逐点贴 `Cxx n=…` 字符串——密集区字符串必互相遮挡。
坐标轴与刻度保留、无网格线。交付前按 zone 裁剪核查重叠。

用户"标注一下,我看你找对了吗"是**核对图**需求:只标已识别的目标
(编号+键值),不要把候选全集铺上图——候选铺满会收到"标注过多了"并
返工。识别目标若已在前几轮删除,当前数据里没有它们,必须按备份找回原
坐标标回图上(备份与当前按 UMAP 坐标对齐取差集),否则用户看到的是
一张"少东西"的图并质疑漏标;图上注明删除轮次与原坐标分组计数。

## 补证据与修复(用户裁决后)

补证据(互斥标志逐基因 pct/mean 三组对照、双细胞判据)与修复路线(kNN 多数票
改归 / 判型改归最近同型簇 / llm_label 同步)的完整配方在
`scrnaseq-annotation-audit` 的 `references/cluster-identity-block-audit.md`,
勿重复实现。本口径侧只记两条硬坑:面板"≥1 基因检出率"在 ambient 下全场
饱和、不作判据(判读只看逐基因 pct/mean);组级统计若各组数值全同,是漏了
组掩码(全数组直接 .mean() 得到的是全局均值)。