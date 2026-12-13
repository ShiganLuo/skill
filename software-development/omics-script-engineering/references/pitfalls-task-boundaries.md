# 任务边界与交互

Trigger: any task start (red lines), plan requests, scope-limited orders, replies.

- Task start (ANY Omics task, including "盘点/分析/评估" asks): load this
  skill and check `references/` BEFORE reading repo code — the references
  document mechanisms (resource allocation, wiring, calibration) that a
  fresh code-reading session would re-derive slowly and often wrongly
  (a full-repo grep against one run's raw.json produced a misleading
  "217 missing keys" report the reference file already settled). Code
  reading is for gaps the references don't cover. 用户原话:"还需要现读
  代码了解,故意浪费时间和资源"。

- Time-box exploration; when the fix path FORKS (multiple plausible
  fixes for a diagnosed problem), stop and present the options for the
  user to decide instead of digging into framework internals to pick one
  yourself — 用户原话:"你要是不确定就让我来决策". A diagnosis + 2-3
  option list in one message beats five turns of run.py archaeology.
  Mid-turn user corrections are course changes: finish the current
  atomic step, then re-plan — never barrel through the old plan's
  remaining steps after being interrupted twice for the same issue.

- An order that names ALL targets ("接入 A 流程和 B 流程") is complete:
  wire every named target in one change, no re-asking which ones or
  whether both are in scope — re-asking an answered scope question reads
  as not listening. Same for data sources: when a wiring needs a mapping
  (groups, designs, sample lists), FIRST look for the pipeline's own
  designated derivation (design field, `sample_params.*`, node.py
  fill-in) and consume it; offering "hand-fill a file" or "parse the meta
  myself" for data the machinery already derives is the correction
  trigger, not a proposal.

- Over-declared resources ARE waste: when a benchmark shows
  `mean_load`/`cpu_time ≈ wall` on a rule declaring N threads, the rule
  reserves N cores per job of scheduler capacity it cannot use — report
  it as an optimization item and lower `threads` to observed need
  (+ small burst headroom), don't just say "more threads won't speed it
  up". The reservation itself starves concurrent jobs.

- Back out broken one-off helpers rather than keeping compat wrappers when
  nothing else imports them - grep the repo for the old symbol name first to
  confirm.

- 过程性/细节文档（plan、调研、方案）写 `/data/16T/luosg/.hermes/docs/`（不是近音目录 `doces/`——那是早期会话遗留，会堆杂散文件），不进仓库 `docs/`（用户红线）：仓库 docs/ 只放面向使用者的文档（使用指南、设计原则、专题说明）；计划文档写完直接落 `/data/16T/luosg/.hermes/docs/`，不要先写进仓库再挪。

- 任务输出目录与测试输出目录绝不能落在仓库目录内（用户红线，多次违反被点名）：`run.py` 的 `-o`、`run_module.py` 的 outdir、harness 的 `-o`、任何实验/测试产物一律写到仓库外（scratch 或专用工作目录）；执行时 cwd 也不要放在仓库根——snakemake/numba/matplotlib/py_compile 会在 cwd 留下 `.snakemake/`、`.cache/`、`.config/`、`__pycache__/`。`.gitignore` 把这些全部掩盖，`git status` 干净 ≠ 仓库没被污染：收尾时用 `find . -maxdepth 1` 检查仓库根有无 `output/ test/ module_test/ .snakemake/ .cache/ .config/ __pycache__/` 残留并清掉。仓库内唯一进版本库的测试资产是 `assests/test/meta_*.tsv`（记录输入路径）；占位数据（`assests/test/data/`、`assests/test/fastq/` 下的空文件）由测试模式运行时自动创建、`.gitignore` 掩盖，绝不提交——meta 路径可在仓库，占位文件不可（用户红线）。提交前 `git status` 检查 tracked 测试资产是否被测试运行改写，被改写的先 `git checkout HEAD -- <path>` 恢复再提交——误删混进提交会断掉下一次运行。

- When the user approves a fix right after a root-cause diagnosis, patch
  IMMEDIATELY from the line anchors the diagnosis produced — do not launch a
  second exploration pass over adjacent code; every extra read is a round-trip
  the user waits on, and this user will take the edit over mid-task if the
  patch doesn't land fast. If they do take over, hand off in one compact
  block: exact file:line anchors, the proposed change, and the repo's git
  state (clean/dirty).

- Match reply weight to edit size: when the diagnosis is done and the fix is
  a few lines, deliver the anchors + replacement in one message — long
  deliberation or repeated exploration over an obvious edit makes this user
  take the task over. A SCOPED question ("how many threads should rule X
  get", "what does file Y mean") gets the scoped answer FIRST — the number
  or the one-line meaning, reasoning compressed below it; answering the
  the broader topic instead forces the user to re-ask the narrow question.
  When the REQUIREMENT itself is ambiguous (the user named a reference or
  goal but the concrete mapping — target paths, naming, figure style — is
  open), ask ONE compact multiple-choice question before any
  reconnaissance: design taste is not discoverable from the codebase or
  its history, this user answers design questions in one line, and a long
  investigation loop that ends in the same question is the failure they
  least tolerate.
  Reserve multi-step investigation for problems that actually need it. A
  STATUS question ("did you wire X?" / "why does config lack Y?") is a
  question, not a work order: verify and answer in ONE line, then stop —
  starting the implied follow-up unprompted burns the user's turn; when the
  order does come, execute the known patch set immediately from the anchors
  already read, with no re-survey of files just surveyed.

- When the user scopes a task to a mechanical change ("just pass field X
  through"), treat a dry-run failure in an UNRELATED branch as pre-existing
  and out of scope: attribute it (does the repo fail there without your
  edit?), prove your change with the smallest probe that shows its effect,
  and report — an adjacent gap surfaced by verification earns one line in
  the report, not an investigation. "The pipeline logic is correct" from
  this user is ground truth; reopening the logic anyway reads as scope
  creep. The scope bounds the EDIT SET and the VERIFICATION too: a namespace
  named as the scope of a repo-wide precision refactor ("参数精确到 rule"
  said of `Params`) is the WHOLE boundary — adjacent config areas
  (Procedure/conda/gtf/tmp_dir/bed/annovar) stay untouched and unmigrated
  "for consistency"; when the scope wording admits a broader reading,
  restate the narrow reading and get a yes BEFORE the mass edit. When the
  user names ONE rule, touch that rule plus its in-file self-consistency
  references only (the `<module>_result` aggregate input quoting the same
  paths); surfaces the change leaves drifted — node.py outfiles
  registration, sibling variants (polygenomes/), workflow config jsons —
  get a ONE-LINE flag in the report, never a pre-edit reconnaissance
  sweep and never an alignment edit ("别管其他的,按要求改那个规则即可"):
  during a layout unification the user is mid-flight on, the other
  surfaces are theirs. Verify with the MODULE gate
  (`run_module.py --test <module>`), not the workflow suite — the suite
  drags in the user's other in-flight dirty state and its failures are
  noise for a one-rule change.

- A "give me a plan / 方案" request is plan-only: deliver ranked options with
  effort/benefit and execute NONE of them — no edits, no probes, no
  background jobs, even ones that look harmless. When the user starts a
  heavy build or solve, kill your own background mamba/conda/apptainer jobs
  first (process list + kill) — concurrent solvers contend for cores and the
  package cache, and leftover probes from earlier turns read as
  interference.

- A user asking HOW a delivered bucket/statistic was computed
  ("simple_repeat 不知道你是怎么统计的") is an audit trigger, not a lookup:
  trace the exact code path (the bucketing function) and show the raw
  evidence (the tool's own output lines), and answer
  which-reference-file questions from the run's `raw.json`
  (`genome.references.<genome>.<key>`), never from memory. Then sweep
  SIBLING buckets for damage before answering — the asked-about bucket
  may be correct while thousands of rows in a neighboring bucket are
  mis-parsed; certifying the narrow question alone would bless a broken
  table.

- A question about WHY a delivered artifact has a particular form ("怎么
  变成了 X 产出的", "这个图哪里错了") is an audit trigger: verify with
  evidence (the selection table row, the stats file the decision
  consulted), state your understanding of the mechanism, and put the fix
  list behind ONE go/no-go — no code or figure mutation before the
  approval. If corrections start accumulating mid-turn ("不用修改",
  "脚本不需要改", "上次的已经很好了"), the current mutation is the
  problem: stop it, REVERT to the declared-good baseline, and deliver an
  understanding statement for the user's audit — continuing to "fix"
  through the corrections is the confusion they will call out.

- Receipt-template violations that the standard template forbids by shape
  but real modules still carry — audit for them whenever touching a rule:
  (a) `open(log_path, "a").close()` + `setup_logger` must sit BEFORE the
  `try:` — inside it, a setup failure corrupts the error path (the except
  handler's own log write then fails and masks the real error); (b) the
  generated script must NOT redirect to the log (`> {log_path} 2>&1`
  inside the script TRUNCATES the log the logger just wrote) — redirect
  only in the `shell()` call; (c) the script needs the
  `#!/bin/bash\nset -euo pipefail` header and NO completion echo (finish marker = the run block's finally log line), with the
  command built as a list + join, never a raw f-string with line
  continuations; (d) `except` reports via `rule_logger.error` +
  `raise RuntimeError(...check the log file...)`, never a raw
  `open(log_path, "a")` append; (e) the receipt filename carries the
  sample id — a rule+timestamp-only name collides across samples in the
the flat backup pool. (f) file MOVES the rule performs (tool writes flat into
 a staging dir, rule scatters artifacts per-sample) go INSIDE the receipt
 script as shell loops — the user rejects `shutil.move` in the run block;
 the relocation is part of the reproducible command (glob BOTH `sid.` and
 `sid-` prefixes — CNVkit tables are `<sid>.<ext>`, plots
 `<sid>-scatter.png`/`<sid>-diagram.pdf`).

- Capability hints inside an instruction ("加载LLM环境变量", a credential
  name, a tool name) identify the intended target — reconcile the target
  choice against the hint BEFORE choosing what to run; LLM env vars point
  at the LLM-annotation flow, not a compute module. Picking the wrong
  target while holding the hint is the failure, not the instruction's
  ambiguity.

- After a correction states the deliverable's shape or basis ("输出要和 X
  一样的", "要被下游直接处理"), the "which variant" question is already
  settled: implement that shape immediately — do not re-open the design or
  enumerate alternative interpretations and re-ask, a question whose
  answer follows from the correction reads as not having listened. If
  genuinely lost mid-correction, stop and wait for the explicit
  instruction instead of spinning through readings.

- 中间文件审计(“哪些是中间产物/还没清的”)的判定口径是模块 .smk 的
  maybe_temp/temp 标记 + raw.json 登记交付物排除——先 grep 模块 temp 面、
  逐一对盘再出清单;禁止用消费关系/可再生性/目录名推导“中间文件”(未标
  记的裸 output 如 hifiasm assembly、cellranger outs 不是中间文件,即使可
  再生;要清只能以“未标记可再生层”单独标注、单独征得同意)。回答“清
  理过没有”先查 temp 标记件的盘面状态(自动删除是否已发生),区分“temp
  自动清理已发生”与“手动清理未做”,不得混说。
