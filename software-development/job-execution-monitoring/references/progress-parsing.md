# 进度解析(snakemake 会话日志,实测校准)

## 标记(verbatim,来自真实日志)

- 步骤进度行:`3 of 82 steps (4%) done` → 正则 `(\d+) of (\d+) steps \((\d+)%\) done`,取尾部最后一条。
- 规则行:`localrule RNAseq_star_align_for_featureCounts:` / `rule xxx:`
  → 正则 `(?m)^\s*(?:local)?rule (\w+):`。**必须行首锚定**,否则 `Error in rule xxx:` 也命中。
- 总步数 = 会话 "X of Y" 的 Y;首会话 Y = 完整 DAG(Job stats 汇总同值)。
- 会话日志位置:流水线运行在 `<工作目录>/.snakemake/log/<时间戳>.snakemake.log`;
  模块运行(task_output 流式输出)可直接解析 `task_output.<执行id>.log` 尾部。

## 逐记录窗口匹配算法(定稿口径)

1. 收集 `<outdir>/**/.snakemake/log/*.log`:限深 6、按 mtime 升序、最多留 20 个。
2. 记录 e 的窗口:`[startedAt, finishedAt + 2min]`;RUNNING/PENDING 则 `to = now + 2min`
   (left slack = 0:会话首写必晚于 startedAt,上一执行的会话必早于它)。
3. `own` = 窗口内 mtime 最大的会话;窗口内无会话 → 兜底 task_output 文本解析。
4. `total` = **全部**会话 Y 的最大值(固定,不随续跑缩小——用户口径:各记录总量相同)。
5. own 会话最后一条 `(x, y)`:`remaining = y − x`,`completed = clamp(total − remaining, 0, total)`。
   例:total=105,own=35/82 → completed = 105−47 = 58 → `58/105 · <规则名>`。
6. `pct = min(99, completed*100/total)`;SUCCESS 恒 100/"完成"。

单会话退化:模块执行 total=y → completed=x,公式同一条,天然退化为 x/y ✓。

## 陷阱(全部来自实锤)

- 顶层目录 mtime 只在增删直接子项时变——深写不刷新;判活/活跃度必须递归查新(限深 4)。
- 续跑会话 Y 逐次缩小(105→82→47),直接显示会让进度"倒退";必须归一到 total。
- 目录按分析复用 = 多执行共用一棵日志树:不按时间窗匹配就串号(用户实锤:"22 并没有运行到第 63 步")。
- B 层结构化源优先:若 `<outdir>/progress.jsonl` 存在(logger 插件事件),
  取最后一条含 `completed_jobs`/`total_jobs` 的行 + 最后 `rule_name`,不再解析文本。
