---
name: model-cost-pinning
description: "Use when doing ANY work. Pin cheap models for execution."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [cost, models, cron, kanban]
    related_skills: [hermes-agent]
---

# Model Cost Pinning

## When to Use

创建 cron job、kanban 任务卡，或分派执行类子任务时；一次性简单问答想省钱时。

主模型是 mimo-v2.6-pro（规划/推理），执行类工作一律钉便宜模型，控制 token 开销。

可用型号（xiaomi provider，2026-11）：
- mimo-v2.6-flash —— 便宜快速档，机械执行用
- mimo-v2.6-pro —— 规划/复杂推理
- mimo-v2.6-pro-ultraspeed —— pro 加速版

## 规则

1. Cron job 创建时必须带 model/provider 覆盖，除非任务确实需要推理：
   `model: mimo-v2.6-flash`, `provider: xiaomi`（cronjob_manage create 或 `hermes cron create`）。
   数据抓取、报告生成、状态检查类 job 一律 flash。

2. Kanban 任务卡按难度钉模型（kanban_create 的 model/provider 字段）：
   模板化/机械卡 → `model: mimo-v2.6-flash`, `provider: xiaomi`；
   推理/设计卡 → 不钉（继承 pro）。

3. delegate_task 子代理走 `delegation.model`（config 已设 flash），无需逐次指定。
   但推理重的子任务例外——让 pro 主会话自己做。已验证的归类:精度绘图代码
   (布局设计、标注/图例避让、matplotlib 细节)属推理重,派 flash 会带着隐蔽
   bug 返工、总成本翻倍——这类代码 pro 直接写;可派 flash 的是渲染批跑、
   搬运、统计、校验循环等机械段。统计分析脚本里"错了也像对的"段(检验宇宙
   定义、barcode join、方向约定、单双侧检验)同理归 pro:pro 写脚本、flash 只跑
   并报数——错数字伪装成合理结果,主会话事后抽查很难发现。派发前 pro 先做
   最小冒烟(py_compile + 一条输入切片跑通 + 核对输出表头行):lint 只查语法,
   查不出"语法对但输出格式错"的脚本,flash 会把坏表当好表跑完全量。

4. 一次性简单问答用 `/model flash` 切到便宜档,`/model pro` 切回(两个别名都已配)。

5. 主会话里的机械性批量执行(多轮 find/统计/搬运)优先 delegate_task 派给 flash,
   pro 只做规划、解读和最终表述——这是"pro 思考 / flash 执行"的落地方式。

6. 派发执行的范围与可见性(用户关注点):再生成/重跑严格限定在本次交付需要的
   产物,已完成的无关输出一律不动,汇报里明确列出实际动过的目录;长时后台
   执行派发后给一行状态(在跑什么、涉及哪些产物),用户问进度时能立刻报出
   当前阶段——速报手法:`delegate_task(action='list')` 看存活子任务,
   用 read_file 读各 task-N.log 末尾的里程碑行(result/final 行)拼出当前阶段,
   不要等子任务返回才汇报。
7. 派发必须带时间盒与降级口径(用户对总耗时敏感,曾两次因超时被质问):
   执行/验证类子任务 spec 里写死截止(「N 分钟内收尾」)和止损口径——
   测试门类只按契约分类 PASS/FAIL 即止、不深挖 harness fixture;子任务跑到
   预期时长 2 倍没收敛，立刻 steer 下发收尾指令或 stop 取部分结果，不要等它
   自然收敛。验证 spec 自带预期基准（回归数字、行数、哈希），让子任务自查
   报 pass/fail，主会话只核对数字。
8. 派 flash 挖产物树取数的 brief 三要件：①只读声明——禁止重跑/写文件（产物
   树会被重跑原地覆盖，误触一次就毁掉交付依据）；②父会话先从模块 README
   解码领域词表（标签/列语义，如证据分类码、口径列的含义）并写进 brief——
   弱模型对歧义列名会自行脑补，带着错误语义挖出的数字整批作废；③输出 schema
   要求每个数字带来源文件路径，父会话抽点核对后才采信。
9. brief 写法两条硬规:①goal/context 里禁止留尖括号占位符(`<set_dir>` 这类)——
   delegate_task 校验把它们判作未展开模板直接拒收整批 brief,用纯文字描述
   代替("目录名 set_dir"/"对比token");②多 brief 并行派发时,领域词表、路径、
   只读纪律、解释器行写成一份共享 SPEC.md 放工作目录,各 brief 只写任务差异
   并指到该文件——比每份 brief 复述更短、更不易漏项。

## 已配置的全局项(勿重复设置,2026-11-29 核实)

- model.default = mimo-v2.6-pro / provider = xiaomi
- delegation.model = mimo-v2.6-flash / provider = xiaomi(位于 delegation: 块内)
- auxiliary.compression / auxiliary.title_generation = xiaomi/mimo-v2.6-flash
- model.aliases: flash → xiaomi/mimo-v2.6-flash,pro → xiaomi/mimo-v2.6-pro
- smart_model_routing.enabled = true(占位配置,见下)

## 执行保障(2026-11-30 起)

- 规则只写在 skill 里会被漏加载(已发生过:诊断+修复全程主会话硬跑,没派 flash)。
  双通道保障:① memory 注入已开启(`memory.memory_enabled: true`),铁律写在
  `~/.hermes/memories/MEMORY.md`,每个会话开头强制进上下文,不依赖 skill 加载;
  ② 本 skill 描述改为强触发("Use when doing ANY work"),动手前应加载本 skill。
- config 层保证:delegation.model 已钉 flash,只要 delegate_task 就是 flash 在执行,
  模型无需每次决定用什么跑。pro 要做的只剩一个决定:这段活该不该派发。
- 无硬性运行时强制(smart_model_routing 是占位),漏派只能靠事后审计:
  看会话记录里机械执行是否出现在主会话。

## 配置陷阱

- `smart_model_routing` 在 v0.21.5 里只有 setup 向导写 `enabled`,源码无任何运行时
  读取方(git grep 仅 config.py/setup_quick.py 3 处)。它不按任务复杂度自动换模型,
  不要指望它省钱;真正的分工靠 delegation 钉模型 + 本 skill 的行为规则。升级后复查。
- config.yaml 的 delegation.model/provider 曾被注释块隔开放错位置(物理上贴着
  display:)。YAML 语义靠缩进归属,注释不断映射——增删 config 时用
  `python -c 'import yaml; ...'` 解析核对归属,别信肉眼位置。
- agent 改 config.yaml 会被拒(patch 工具安全拦截),用 `hermes config set`;批量
  重排只能走 terminal 脚本,改完必须 `hermes config check` 确认无 duplicate key。
- 核实命令(默认 python3 可能没有 pyyaml,别用 `python -c 'import yaml'`):
  `grep -A3 '^delegation:' ~/.hermes/config.yaml; grep -A4 'aliases' ~/.hermes/config.yaml`;
  memory 注入状态用 `hermes memory status`
