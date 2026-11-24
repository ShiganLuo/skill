# Omics 运行观测:进度事件与 meta 规范(2026-11-13 实战沉淀)

## snakemake 进度的三个来源(优先级从高到低)

1. **logger 插件事件(官方结构化)**:snakemake ≥8 的 `--logger` 插件机制,类型化事件
   `WORKFLOW_STARTED`(任务总数)/`JOB_STARTED`/`JOB_FINISHED`/`JOB_ERROR`(带 rule_name)/
   `PROGRESS`(completed_jobs/total_jobs)。社区现成实现 `snakemake-logger-plugin-snakesee`
   把事件落成 JSONL(`{"event_type":"progress","completed_jobs":1,"total_jobs":10}`)。
   给平台/工具做进度上报时,让框架写 `<outdir>/progress.jsonl` 即可,不要自己数任务。
2. **snakemake 控制台文本**:`N of M steps (P%) done` 行(完成计数+百分比)+
   `(?m)^\s*(?:local)?rule (\w+):` 行(当前规则=阶段名)。注意 **run.py 流水线运行时
   snakemake 控制台落在 `<工作目录>/.snakemake/log/*.snakemake.log`(取 mtime 最新),
   不在 run.py 的 stdout**;run_module.py 模块运行才把 snakemake 输出直接流到 stdout。
3. `Job stats:` 汇总 / `Execute N jobs`(总步骤数,注意增量续跑时 N 只含本次新跑)。

## meta 规范(每流程固定列)

- 规范文件:`Omics/assests/test/meta_<流程名>.tsv`(注意目录拼写就是 assests)——
  表头=该流程的固定列,附示例行;`meta_tsv_filling.md` 是逐列填充指南。
  例:RNAseq 是 8 列(sample_id/organism/group/data_id/design/fastq_1/fastq_2/
  contaminated_organism),CLIP 少 organism 等列。按流程给用户填 meta 时以此为准并校验列集。
- **organism 列空会被读成 'nan'** → MetaUtil 报 `Unknown organism alias 'nan'`
  (Known aliases: GRCh38/GRCm39/Mmul_10),死在 snakemake 之前——是数据问题不是启动方式问题。
- 模块输入布局约定:`indir/<样本>/<样本>_1.fq.gz`(+ `_2` 双端)。

## run_module.py `--config`(2026-11-13 已接线)

曾是死 flag(help 声明但未消费,列表覆盖会丢)。现语义:模块 JSON 为底 → `--config` 用户配置
深合并覆盖 → CLI 点号参数最后压。改动在用户 Omics 仓库(run_module.py),可还原。

## 进程观测小坑

- `ps aux` 会截断长命令行(snakemake/apptainer 命令行极长),判断"执行进程是否还在"
  必须用 `pgrep -f <特征串>` 或 `ps ww -A -o args`,否则误判进程已退。
- 后台 worker/容器重建会连带杀死带管道的孤儿进程(stdout 管道断裂 → SIGPIPE)——
  脱离调度的长流程不要在它跑的时候重建执行端容器。
