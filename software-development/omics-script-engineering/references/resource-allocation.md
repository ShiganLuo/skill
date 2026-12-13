# Omics 资源分配机制速查(resource allocation map)

当前机制(方案 A-D 全部落地)、已知陷阱与剩余待办。资源相关改动前先读本文件;
规则声明接线的表单规范见 `snakemake-module-wiring.md` 的 Per-rule resources 节。
完整设计、决议与分阶段状态以 repo `docs/resource-balancing-proposal.md`
为准(总目标 = makespan 最短;阶段 2-4 的价值看约束项不看 makespan)。

## 现状(A 主机感知 + B 数据感知全量 + C 重试 + D 基准闭环,均已实现)

- **rule_res(name, input_size=None, attempt=1)**(`modules/common/common.smk`,
  唯一定义):四步固定顺序 —— 静态合并(`resources.default < resources[name]`)
  → scale 两段式缩放(配了 `scale` 段且传了 input_size 才生效)→ attempt
  翻倍(`× 2**(attempt-1)`)→ 主机 clamp(**必须最后**,放大值绕不过预算)。
- **全仓库 ~417 处 mem_mb 声明均为 lambda 形态**,静态写法已不存在;新规则
  必须沿用 lambda 模板:
  `mem_mb = lambda wildcards, input, attempt: rule_res(
  "<key>", input_size=input_size_named(input, "bam"),
  attempt=attempt).get("mem_mb", N),`
  命名键用 `input_size_named(input, 'bam'/'fastq'/'vcf')`(key 不存在时
  自动回退整表求和,位置输入规则不会 AttributeError);聚合类规则用
  `sample_count()`(跨 genome_paired/single_samples/samples 去重)。
- **两段式缩放公式**:`mem = base × (fixed_frac + (1−fixed_frac) ×
  input_size/ref_input_size)`,clamp 到 [min_mem_mb, max_mem_mb]。
  config 段五字段必填;fixed_frac 按规则(子命令)内存行为给(索引驻留型
  ≈0.9、增长型≈0-0.3);ref_input_size = 手调值验证时的输入规模。
  已配 scale 的 workflow 锚定历史输入中位数:RNAseq bam 1.9GB、DR 4.6GB、
  Mutation 5.4GB、Fiberseq 59GB(Totipotency 批)、scRNAseq 23.8GB、
  LRtranscriptome 770MB。单参数幂律与 per-host 覆盖层均已被否决,勿再提。
- **主机感知**(run.py):`detect_host_profile()`;`-t` 缺省 auto = cpus−2
  (上限 256);多工作流内存按输入字节加权切分(取不到退均分,份额下限
  min(总/N, 8GB));运行结束写 `run_summary.json`。
- **clamp 双通道**(同源同值):raw.json 注入 `resource_caps`;模块 config
  由 CmdUtil `_sanitized_env` 按各进程 `--configfile` 导出
  `OMICS_RESOURCE_CAPS` 环境变量。mem_mb ≤ 预算×0.8、threads ≤ cpus,
  截断做在返回的 dict 子类的 get/__getitem__ 上(调用点 fallback 同样
  被封堵)。run_module.py 独立运行无 caps 即无 clamp。
- **方案 C**:run.py `--restart-times`(默认 2)透传 snakemake + rule_res
  attempt 翻倍。已知偏差:snakemake 无原生按因重试,v1 对所有失败重试;
  OOM-only 分类未做(`benchmarks/<rule>.OOM` 标记机制保留给未来 wrapper)。
- **方案 D**:376 个执行型规则带 `benchmark:`(路径 = 该规则 log 路径去掉
  扩展名后内嵌 `.benchmark.<ext>`,如 `ngs_disambiguate.benchmark.tsv`);
  128 个聚合/dummy 规则(无 shell/run)不配。校准脚本
  `src/common/util/calibrate_resources.py`:在 workflow 输出目录下运行,扫描
  `benchmarks/*.tsv` 追加进 `resource_history.tsv`(append-only),按规则
  取 p90×安全系数(默认 1.3)出 `resources_suggest.tsv`(≥3 点才正式
  建议、单次调整限幅 ±30%、.OOM 标记按删失下界处理)——只出建议表,
  人工审核后合入 config,脚本绝不自动改写。
- **config 覆盖完整**:16 个 workflow 的 resources 段对所有被引用的
  rule_res key 显式(曾缺 138 条静默落到 default;补齐值 = 调用点
  fallback,行为等价)。config 一级键序:Params, genome, env, resources,
  Procedure, outfiles, ROOT_DIR, tmp_dir。
- **genome 索引字段统一为 fai_index/dict_index**(legacy fai/dict 已从
  config 层删除;模块内部 'fai' 键名不变,由 subworkflow 从 fai_index
  填入,node.py 自动回填也填 fai_index)。数据库 `/data/16T/Database/
  Reference/` 下五个参考的 .fai/.dict 已预构建,config 指向真实文件后
  gatk_index 规则跳过。

## 已知陷阱

- **benchmark 指令三约束**:路径必须携带与 output/log 相同的 wildcards
  (静态路径 + 带 wildcard 规则 = "Not all output, log and benchmark files
  contain the same wildcards" 假死);不接受 callable(只有 input/log
  接受);从规则的 log 表达式派生路径(同 wildcards 天然防多 job 写同一
  文件)。dummy/聚合规则(无 shell/run)配 benchmark 无意义。指令值保持
  单行——多行括号表达式会被 snakemake 解析器当成新指令。
- **对 .smk 做批量 regex 改造必须按 rule 块定界逐规则处理**,并跑全量
  workflow dry-run + `run_module.py --test all` 验证:朴素插入曾产生
  rule 头后多余空行(IndentationError)、多行条件表达式被截断
  (SyntaxError)、从错误作用域匹配到命名键(运行时 AttributeError:
  InputFiles has no attribute 'bam')。单 workflow 通过不代表其余 15 个
  通过。
- **删除"重复"的 config 字段前先 grep 整条消费链**:config 层看似冗余的
  键可能是模块层不同名键的来源(subworkflow 从 genome_ref.get("fai")
  填模块 config 的 "fai")。统一 = config 层只留一套名字 + 改 subworkflow
  传参 + 改 node.py 回填 + 删 schema 旧字段,模块内部键名不动。
- **dry-run 占位文件伪尺寸**:snakemake dry-run 为缺失中间输入生成
  ~78KB 占位文件,scale 规则读到假尺寸(常落 min_mem_mb)。公式验证用
  单元级检查或真实运行;dry-run 只证明链路通。
- **common.smk 的 logger 不支持懒格式化**:`from snakemake.logging import
  logger` 后 `logger.warning("%s", v)` 原样打印模板;一律用 f-string。
- **run.py 的"私有"helper 被 run_module.py 导入**:`_detect_total_mem_mb、
  _collect_bind_paths、_detect_singularity、_merge_singularity_args` 四个
  名字不能改,重命名即在 run_module import 期炸掉。
- 验证协议(基线先行、git stash 补救、≥3 次重复、按阶段期望效应量)见
  tech-design-doc skill 的 evaluation-and-calibration.md。

## 剩余待办

- **改前基线未跑**(方案代码先落地了):HEAD 已含改动,需在旧 commit 上
  跑跑分集归档后再验收各阶段;跑分集 = 0.5/5/50 GB × 2-3 workflow,
  含一个多工作流并发配置。
- OOM-only 重试分类(wrapper 写 .OOM 标记 + 只对 OOM 消耗重试)。
- 校准数据积累:每次真实运行后跑 `src/common/util/calibrate_resources.py`;数据
  足够后 scale 公式退为冷启动插值(查表/插值优先)。
