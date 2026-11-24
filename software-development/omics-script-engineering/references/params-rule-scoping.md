# Params 精确到 rule(Omics 配置参数按 rule 精准控制)

硬门(每次动 Omics 配置/参数相关代码都适用):

- 键形状 `Params.<module>[.<genome>/<counter>].<rule_name>.<key>`;消费 rule 的
  键段必须等于该 rule 的真实规则名;同一 key 被 ≥2 个带 run/shell 的 rule 消费即
  违规(纯聚合 `*_result` 仅 input: 不算消费者)。禁止共享回退读取。
- 范围仅限 Params 命名空间:范围字面穷尽 = Params 内所有键 × 所有消费 rule。
  Procedure/conda/gtf/tmp_dir/bed/annovar 等非 Params 运行时配置保持原有顶层
  形态与原有读点——不迁移、不按 rule 化、不改。脚本内部命名(函数签名、局部
  变量)也不在范围内:只统一 config 键名(json 模板/schema/subworkflow 三面)。
  要求里的范围词只按字面作用于它点名的命名空间;子范围取舍自己定并陈述结论,
  不把决定权抛回用户。
- config 读取写全量路径字面链
  `config.get("Params", {}).get(...).get("<rule>", {}).get("<key>", 默认)`;禁止
  resolver/helper 函数包一层(rule_param 式),禁止只喂读点的 section 别名变量;
  模块全局区禁函数/缩写别名(modules.md 623-675 是硬规范,动 .smk 前先读全文)。
- 键名统一 = 直接删旧键(image_formats → formats 一例),不做新旧兼容回退;
  raw.json/模板可无损覆盖,旧项目不迁移。
- 纯聚合 `*_result` 规则(仅 input:、无 run:/shell:)不带 `threads:`/`resources:`
  ——资源只属于可执行 rule。
- 重构前先 commit 全部在途改动留基线——用户要对照 diff 审查重构。

## 审计(全量,不做抽查)

`scripts/audit_rule_params.py [ROOT]`(默认 Omics 仓库根):静态映射每个参数
读点→消费 rule,输出五类 finding:

| finding | 含义 |
| --- | --- |
| SHARED | 同一 key 被 ≥2 个消费 rule 读 → 必须拆成每 rule 子键 |
| SCOPED | 消费 rule 的键段不含其 rule 名 → 键没挂到该 rule 下 |
| EXTERNAL | 信息性:Params 之外的运行时配置(Procedure/conda/gtf/...)——范围外,保持原样,不迁移,不算违规 |
| HELPERS | 全局区包 config 读取的函数(input 函数豁免)→ 内联成字面链 |
| RAPPEND | R argparse `action='append'` + `default=NULL` 坑(见下) |

SHARED/SCOPED/HELPERS 有 finding 退出码 1;EXTERNAL 列印即可。

## 迁移配方

1. commit 全部在途改动留基线。
2. 读 modules.md 全文(全局区、回执双写、多格式出图规范)。
3. 跑审计脚本拿全量违规清单(几百 rule 级,不许抽查)。
4. 一次动齐整个改动面:smk 读点 → config 模板 → schema → node.py/subworkflow
   组装(Params 整段转发,不做子集拷贝)→ README/modules.md 文档。
5. 大批量并行改:子任务按模块族切分,每个子任务只许动自己目录(smk/模板/接线
   所有权分开);任务规范写进 scratch 文件、context 只给路径+范围——长规范内联
   进任务 JSON 会转义破裂。
6. 验证三连(收尾必跑,不许只 dry-run 猜):(1) 全仓 .smk python tokenize
   扫描(抓嵌进 params 块的游离顶格行、丢尾逗号——并行补丁在编辑接缝处必出);
   (2) `export PATH=<smk env>/bin:$PATH` 后 `python3 run_module.py --test` 全量;
   (3) 对任务声明"不许动"的子系统,把 config 读取行与基线 `git show <base>:<f>`
   逐行比对——"未改动"必须字面成立(引号风格、`or X` 尾巴都算差异)。snakefile
   必须真被解析——harness 对解不出目标的单元会空转 PASS,对静默单元直接
   `snakemake --dry-run/--list-rules` 指定目标补验;最后 `python3 run.py --test all`
   全流程。

## 测试模式(回执对照)

`run.py --test`:真实 DAG + `OMICS_SCRIPT_ONLY=1`(--forceall --keep-going),每个
run 块末尾单分支守卫 `if not SCRIPT_ONLY: shell(...)`——回执脚本照常双写落盘但
不执行工具。禁止 touch/创建占位输出冒充产物:占位文件毒化 mtime,旧产物在下一
次对照里看起来像新构建。跨版本 diff 回执目录(log/cmd)即参数传递语义对照:
语义没变 = 回执逐行一致。

## R argparse 坑

R argparse(包)把 `add_argument(..., action='append', default=NULL)` 翻译成
Python `default=[None]`,解析值永远带一个 NA 哨兵(`--format png` 得
`c(NA, "png")`,不传得 NA),消费端校验必炸。`action='append'` 一律省略
`default`(不传即 None,调用侧 `is.null` 回退成立)。

## 配置派生值规范化与跨界面键漂移

- `str.join` 对纯字符串会拆成字符("a\tb" 写出 "a\t\tb");只 join 列表。同类:
  `cfg.get(k, "png") or []` 在键缺失时返回字符串(非空串为真),`for x in "png"`
  逐字符迭代——下游幻影条目。先规范化:`v = cfg.get(k) or [default]`(默认值
  用列表)、`isinstance(v, str) -> [v]`,再校验 list-of-str 快速失败。
- 注册侧与 rule 侧必须读同一个 config 键、同一回退表达式——单复数键漂移
  ("format" vs "formats")让注册目标与产物静默分叉。模块模板 json 里还有死键
  (json 里的 `sample_vcf_dict` 而 smk 读 `sample_somatic_vcf_dict`)——
  `run_module.py --test` 只验 schema 形状,从不验跨面键一致。模块审计要 diff
  三面:模块 json 键 vs smk 的 `config.get(...)` 读点 vs subworkflow `*_config`
  字典键。builder 往 `*_config` 挑键拷贝的必须整段转发模块 `Params`(选择性
  拷贝静默丢后来新增的键:模块读得到的 `formats` builder 没转发,回落代码默认
  值,看起来像配置过)。注意跨边界的形状变化:subworkflow 把工作流的
  `Params.<module>` 块作为模块的 `Params` 字典传入,所以同一字段在 raw.json 是
  `Params.<m>.x`、模块 smk 里是 `Params.x`——模块读工作流侧点路径从不报错,
  静默回落规则默认值(错误物种词表、过期阈值:看起来配置过其实从没生效)。
- 带 scope 前缀的配置列表(`tissue:ref:treat[=label]`)同理:每 wildcard 的
  run 块必须按自己的 scope 前缀过滤并在本 scope 无条目时报错并点名 config 键,
  node.py 注册门控用同一过滤表达式——否则每个 scope 的 job 收到所有 scope 的
  条目(argparse 报的是兄弟 scope 的值,如 "Unknown tissue 'X', define it with
  --h5ad first"),空 scope 拿到没人能建的目标。
