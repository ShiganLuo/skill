---
name: scrnaseq-hypothesis-verification
description: Use when verifying scRNA-seq hypotheses. Controls + audits.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [bioinformatics, scrnaseq, verification, cell-communication, nichenet]
    related: [scrnaseq-phenotype-evidence, te-expression-analysis, gene-set-enrichment, omics-module-runs]
---

# scRNA-seq 假说验证(判据补齐 + 阴性对照 + 稳健性)

Verify hypothesis claims built on pipeline outputs (GSEA fold-back axes,
communication edges): fill the pending judge criteria, run negative
controls, and stress-test robustness. Claim wording stays at
"特征基因集位移" level; everything is single-donor effect sizes.

## When to Use

- A figure/README states hypotheses (e.g. "XX 轴回折") and the judge_table
  carries pending 判据 (ligand→target attribution, common-driver check).
- "如何验证这个假说" — design the verification layers, then execute.

## Verification layers (each answers one question)

1. **Ligand→target attribution (NicheNet-style)** — can the sender ligand
   explain the receiver's shifted genes? Wilcoxon one-sided (greater) on
   NicheNet ligand-target regulatory potential: test genes vs background,
   AUC = U/(n1·n2). Test objects: judge rows' set genes vs top_edge ligand;
   figure edges' receiver fold-back DEG genes (padj<0.05 both contrasts,
   opposite log2FC signs) vs edge ligand. A random-ligand negative control
   (≥100 sampled ligand columns, empirical p, above_random flag) is
   MANDATORY — see pitfalls.
2. **Common-driver control** — are the fold-back sets/edge genes themselves
   members of the upstream-driver's signature gene sets (e.g.
   HALLMARK_ESTROGEN_RESPONSE_EARLY/LATE for hormone withdrawal)?
   Hypergeometric sf(k-1,N,n,K) + Fisher OR, universe = union of tested
   DEG genes across both contrasts; BH within each test family. A set
   passing this weakens the communication-propagation reading (common
   driver suspicion); a set failing it does NOT prove propagation.
3. **Single-cell orthogonal readout** — re-narrate pseudobulk GSEA shifts
   per cell: sc.tl.score_genes (normalize_total 1e4 + log1p,
   ctrl_as_ref=True) + per-cell AUC = P(exp > ctrl) per drawn
   (set, cell_type, contrast). 100% direction agreement = shift is not a
   pseudo-rep split artifact. Record absent_from_features genes, never
   zero-impute.
4. **Robustness re-runs** — pseudobulk re-split with patched seeds (copy
   pseudobulk.py to scratch, change its per-cell-type seed constant) and a
   cell-count-balanced downsample variant (per sample × cell type to the
   3-sample minimum); rerun DEG + preranked GSEA on the key sets only;
   compare NES SIGNS to originals. Report the fragile combos honestly.
5. **Source-table consistency audit** — join every derived table's
   statistic against its canonical source (e.g. judge follower_nes vs
   overview summary NES). Sign mismatches = staleness until proven
   otherwise; see pitfalls before calling it a bug.
6. **TE extension (scTE projects)** — candidate upstream trigger: TE
   family/subfamily two-step fold-back in the responder cell types
   (nominal padj<0.05; family median signs; ERV/LTR flagged). Wording:
   TE 表达位移 only — 10x polyA is blind to Pol III TE RNA, no
   derepression/viral-mimicry claims.
7. **External replication candidates** — GEO/Europe PMC sweep for
   datasets that could re-test the axes; every row carries a source URL;
   report empty categories explicitly (e.g. "ovarian transplantation +
   uterus transcriptome = 0 datasets found").

## Pitfalls

- MWU against a dense ligand-target prior is permissive: random ligands
  reach the same AUC range as real ones and every large gene set scores
  "enriched". Without the random-ligand control the attribution result is
  worthless; read AUC and above_random, not the Wilcoxon p.
- NicheNet prior availability: saeyslab GitHub rda URL 404s (file never
  existed there); zenodo full matrix (~1500 ligands) is IP-blocked from
  this host. The 688-ligand human matrix ships as Git-LFS inside
  Coufal-Lab/NicheNetPipeline (inst/extdata/ligand_target_matrix.rds) and
  is downloadable via the LFS media endpoint — cache the .rds and load
  with readRDS. Ligands absent from the prior are reported
  "ligand_not_in_prior → pending", never silently dropped.
- Sign mismatches between two product tables usually mean one consumed a
  STALE upstream (check mtimes against the upstream regeneration time
  first). Fix by re-running the producing MODULE (run_module.py, receipts
  + provenance) against current inputs — never hand-patch the table. After
  a module re-run, re-run every judge-dependent verification script and
  keep *_prerun.tsv copies of superseded outputs.
- "ECM-receptor interaction" (KEGG) is absent from
  Human_ReactomePathways.gmt; take set membership from the pipeline's own
  go_kegg_sets.gmt and cross-check set size against ora_up_K.
- Pseudorep splits in pseudobulk.py are deterministic (seed=42+i per
  cell type): an unpatched rerun reproduces identical outputs. Test split
  sensitivity via patched-seed copies in scratch, out-dir in scratch —
  never touch the product tree.
- Robustness GSEA via gseapy prerank: NES magnitudes are NOT comparable
  with the pipeline's fgsea; compare signs only and say so.
- Prefer an exact-test universe you can state (union of tested DEG genes);
  HALLMARK negative results do not exclude indirect regulation — the sets
  are limited, word it "在 HALLMARK 集口径下无富集证据".

## 推断逻辑(每层排除哪个威胁 — 结论只在排除完威胁后成立)

验证 = 排除法,不是证明法。假说是转录层方向性主张,每层检验否定一个
"假象/替代解释",全部通过才给证据等级,且等级永远停在"特征基因集位移":

1. 归因层的效力来自先验独立性(NicheNet 先验源自配体扰动数据,不是本数据
   自证)——自产先验上的"归因"没有验证力。阴性对照(随机配体)同理:
   没有经验零分布的富集检验在稠密先验上人人显著,不可解释。
2. 正交读出层的效力来自绕开被质疑的构造(单细胞 AUC 不经过伪重复聚合),
   换一个独立读出仍见同向位移才排除"聚合伪影"。单供体只报效应量,
   逐细胞 p 值是伪重复假阳性来源(Squair et al. 2021, PMID 34584091)。
3. 稳健性层直接检验偶然性:换种子/抹平细胞数后方向保持才算稳;幅值不可
   比的实现(gseapy vs fgsea)只比符号。
4. 替代解释对照(如激素共同驱动)逻辑不对称:阳性削弱假说,阴性只排除
   该口径下的一种解释(HALLMARK 覆盖有限),措辞留余地。
5. 一致性审计是前置有效性检查:两表同量不一致先查 mtime 判陈旧、重跑
   产出模块,不手改表、不先谈统计。
6. 相容性线索(TE 等)不构成验证:缺扰动、缺空间、平台有盲区,只进展望。

## Results-doc structure & 讲解:现象 -> 假说

假说写成/讲成"现象 → 假说",不要"结论摘要 + 推导过程"两节并行——两节必
然重复,会被要求合并成一节:

- 一节 `现象 -> 假说`:每个假说 = 粗体标题 → 现象三步 → "→ 假说:"句;
  假说 3/残差/口径边界等附加条目收在节尾。现象 = 观察 + 数字(看到了
  什么);假说 = 成因机制主张(干预经何种机制导致这些现象),不是现象复述、
  更不是结论;机制主张只写机制链,指向文末"假说的文献支持"分层。
- 现象三步的固定骨架:① 发生回折/位移的细胞是谁 —— 含严谨界定:门槛定义
  (如双步 GSEA padj<0.05 且方向相反)、过门槛组合在各细胞类型的分布、措辞
  停在"集中于 X 细胞"而非"全部细胞";② 细胞通讯发现 —— 头部边的结构
  (配体类 → 受体类、发送端/接收端各是谁),边表有无经典因子对决定措辞档位
  (如"损伤-警报素轴"而非"炎症程序激活");③ 细胞比例变化 —— 代表数字
  一组即可,顺带点出它兼作组成混杂提示。
- 现象陈述先给变化趋势(如切除后上移、移植后回落),再给广度(涉及几类
  细胞/几套集,两个维度的计数);应激类特征标为应激/损伤特征,但保留官方
  集名。
- 数字只留代表值(一个代表数 + 区间),分布计数放括号——细节数字灌水会被
  纠偏("过于关注细节数字")。被问"假说怎么从图得出"时,自顶向下给三步
  关键点,不按面板逐个摆统计量。
- 每步现象的措辞口径与主结论一致(特征基因集位移、共表达推断、回折 ≠ 恢复
  基线),边界句跟着最接近的那步走,不攒到文末一次性堆。

## Figure panel scoping (user convention)

- 组成/计数面板只画该图自己的分析面板(如 A–D)出现过的细胞类型,逐图从
  行集表取范围,底表存跨图并集;不发明"主张细胞/背景细胞"这类数据里不存
  在的类别(按方向同向划组只是编排,不是数据类别),假说引用谁由现象文字
  指认。
- 每类细胞一种调色板色,严禁把非主张类型灰显作"背景"——背景柱彼此不可
  分,Pericyte 这类灰色调色板还会与背景灰撞色,会被纠偏。密度高时逐条数值
  用 rotation=90 小字号标注;图例条目 = 面板实体集,不放颜色条。
- 描述性细胞计数用原始计数(raw counts,直接按样本 × 细胞类型统计标注
  h5ad),不用伪重复求和充当口径;若沿用伪重复表,先逐格核对"互斥划分
  求和 = 原始计数"再声称无重复,文字口径一律写 raw counts。

## Delivery layout

verification/ dir beside the hypothesis figures: one TSV per layer,
scripts/ (rerunnable, path-hardcoded templates), a methods README.md (statistic definitions, sources, deviations, citations verified against PubMed), plus a synthesis report in ~/.hermes/docs/. The methods README
must carry a 推断逻辑 section (threat→test mapping — the section above):
definition-only methods docs draw "为什么可以验证" challenges. The results
README carries one 现象 -> 假说 section organizing the conclusions (see
above), and its 统计量定义 must name each panel's statistic source (e.g.
raw counts from the annotated h5ad). For the
results-overview figure use the canonical panel scheme in
references/verification-figure-panels.md. Snapshot old outputs
as *_prerun.tsv before refreshing against updated inputs. Cite software
papers by PMID (verified), not from memory.

## Reference implementation

/data/16T/luosg/output/luanchao_mulatta/scRNAseq/function/cell_communication/Uterus/scTE/middle_age_intervention/hypothesis_comparison/verification/
— scripts/nichenet_attribution.R (with random-ligand control),
p2_hormone_common_driver.py, score_modules_auc.py, nes_consistency_audit.py,
te_foldback.py, gsea_robustness.py + SPEC.md (shared conventions brief for
delegated runners: read-only discipline, contrast direction, output schema
with source paths per number).