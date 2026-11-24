# run_module 默认目标解析与 output 声明（2026-11 TransEffect 实测）

run_module.py 的默认目标生成器（`_eval_output_exprs`）用正则抓每个 rule 的
`output:` 块，把每条语句放在只有 `outdir`/`wildcards`/`os`/`config={}` 的命名空间里
eval。以下写法会静默丢弃输出模式（症状：`No output patterns generated`）：

- `expand(outdir + "/{name}", name=TABLES)` — expand 与模块级变量不在 eval 命名空间；
- 模块级变量（如 `name=SOME_LIST`）；
- `output:` 块内的 `#` 注释行 — 会粘进下一条语句使其变成赋值语句，eval 失败被跳过。

合规写法：

```python
output:
    report = outdir + "/teffect_report.md",      # 字面量拼接,可 eval
    program = (outdir + "/program_overlap.tsv") if config.get("gmt") else [],
```

条件输出用 `... if config.get("<key>") else []`：解析器里 `config` 是空 dict，条件
为假、模式被跳过；真实 Snakemake 用模块 config 判定，行为正确。`expand()` 只
用于 `input:`（input 不经过该解析器）。

命名输出（`name = expr`）会被剥掉左侧名字只 eval RHS——保持每条语句单一表达式
（顶层逗号会被切成多条语句）。

验证方式：`python3 run_module.py -m <module> --dry-run` 看 `wrapper: ... (patterns: N)`，
N 应等于可 eval 的输出条数；再用 `snakemake -s <wrapper> --configfile <cfg> -n` 看
Job stats。条件路径（gmt 有/无）各验一次。
