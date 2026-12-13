# Benchmark 资源校准闭环(calibrate_resources.py)

Omics 仓库 `src/common/util/calibrate_resources.py`:snakemake benchmark tsv →
`resource_history.tsv`(append-only 累计)→ `resources_suggest.tsv` →
`--apply` 写回 workflow config(`config/<Workflow>.json`)。对应
docs/resource-balancing-proposal.md §6。默认安全系数 1.3、±30% 阻尼、
MIN_POINTS=3、拟合最小跨度 3×。

## 步骤

1. 归集观测:每轮运行的输出根(`results/N/<Workflow>`)递归收
   `**/*.benchmark.tsv`。跨运行累积时每个根一个 `--root`,且必须显式
   `--history` 指向共享累计表(单 root 默认 `<root>/resource_history.tsv`);
   共享表放跨运行可见处(如 `results/<Workflow>_resource_history.tsv`)。
   内容键去重,重复校准不重复追加。
2. 先不带 `--apply` 跑,逐列审建议表:
   - `delta_pct`:建议 vs 已声明,±30% 单次限幅(damped)。
   - scale 拟合块:`fit_n`、规模跨度(动 `ref_input_size`/`fixed_frac` 的
     门槛 n≥3、≥2 个规模、跨度 ≥3×;门槛不足只校 base、scale 形状保留)、
     `curve_delta_max_pct`(新旧曲线 ±30% 护栏,不达标二分回缩)。
   - `note`:拟合达标新建 scale 的 min/max 暂定 0.5×/4× base,须人工审定。
3. `--apply` 写回 config:`resources.<rule>.mem_mb` 必写;拟合达标同步写
   `scale.{size_metric,ref_input_size,fixed_frac,min_mem_mb,max_mem_mb}`。
   护栏:存量声明值的调整须 n≥MIN_POINTS(不足不动);config 里不存在的
   规则键 n≥1 新建锚定;OOM 删失点处新曲线 ≥ 删失 rss × 安全系数。
4. io_bandwidth_mb_s 只出建议、绝不自动写回(设计 §10.1)——人工合入或
   备档待 smk 发射点接入;报告里点名未合入的 io 及其建议值。
5. 写回后单独 commit config 变更,message 记数据来源(结果编号)、历史行数、
   写回/未动条数、待人工审定项。历史表与建议表路径一并报给用户。

## Pitfalls

- benchmark 文件名即规则名;按对比名等动态命名的 benchmark
  (`<contrast>.benchmark.tsv` 类)归属不了规则键,会被"不猜"丢弃并计数。
  要吃进这类行,先在脚本的 RULE_ALIASES/SUFFIX_ALIASES/LAYOUT_ALIASES 加
  固定映射;报告必须带丢弃行数——丢弃是归属映射缺口,不是数据不存在。
- PE/SE 共用 benchmark 文件名的规则按 raw.json 样本布局逐行归属,归属失败
  行丢弃;规模口径来源混杂(原始数据 vs job 输入)时拟合只用 job 输入行,
  note 会注明口径,报告引用 note 原文而不是自行解释。
- 规模列来自 `.snakemake/metadata` 的真实输入(与运行期 rule_res 同口径),
  回退 `common/1_raw_data/<sample>/`;跑校准前别清 metadata,取不到规模的
  行不参与 scale 拟合(留空、不猜)。
- 旧版历史表(缺 input_size_mb/io 列)自动迁移但旧行留空;跨运行共享历史
  建议新起一份、从各轮 benchmark 重新归集(数据都在盘上),不要拼接旧表。
- "n<3 未动"的规则在报告里列名;其建议值是信息性的,不是漏写。静态规则
  (无 scale)只有 p90×1.3 一个数;配 scale 的规则校准对象是整条曲线
  mem = A + B×size,基准点等值换算回三参数,别把静态值和曲线参数混读。
