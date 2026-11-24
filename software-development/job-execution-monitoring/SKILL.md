---
name: job-execution-monitoring
description: "Use when debugging job execution state, probes, or progress."
version: "1.0"
author: "curator"
license: "MIT"
tags: [execution, state-machine, probe, callback, progress, monitoring]
related_skills: [e2e-api-probing, docker-container-host-access, bioplatform]
metadata:
  hermes:
    tags: [execution, state-machine, probe, callback, progress, monitoring]
    related_skills: [e2e-api-probing, docker-container-host-access, bioplatform]
---

# 任务执行生命周期监控(状态机/探测/回调/进度)

## When to Use

- 平台/编排系统的长任务执行:状态不同步(进程没了还显示 RUNNING / 进程在跑却显示失败)、
  终态判定、回调/心跳契约、断点续跑的进度显示口径设计或排障时。
- 用户追问"为什么不刷新/为什么显示的数不对/状态有几个"这类执行监控语义问题时。

平台侧长任务执行(派发→运行→终态)的设计与排障语义。来自一个真实执行平台的多轮用户纠正,
每条都被实战校准过——进度口径尤其被用户连续纠正三次才定稿。

## 1. 状态机语义

1. **终态是封口**:SUCCESS/FAILED/CANCELLED 落定后不自动翻转,探测只跟踪 RUNNING/PENDING。
   用户期望"动态恢复"时,说清终态为何封口 + 提供显式重开通道(重新执行/续跑),不要指望展示层自愈。
2. **双通道定案**:执行端回调 = 权威(秒级,所有退出路径都要发:正常/异常/信号+atexit);
   周期对账探测 = 兜底(执行进程丢失、worker 失联)。回调没接通前,用户会看到分钟级滞后——如实说明。
3. **worker 的终态可能是陈旧结论**(上一世代任务记录/容器重建/孤儿)。判活要有独立证据:
   产物活跃度(输出树 mtime **递归查新**,限深;顶层目录 mtime 只在增删直接子项时变,
   长任务只写深层文件会被误判静默)。终态结论在产物仍写入时压住不定案,静默超窗口(如 10 分钟)才定案。
4. **杀进程要杀进程组**(setsid + `kill -- -pid`):只杀 wrapper 留孤儿;孤儿 stdout 管道随父容器消亡
   → SIGPIPE 带走进程(重建执行端容器=误杀正在跑的孤儿)。
5. **同工作目录禁止并发执行**(派发入口拒 RUNNING/PENDING)——目录复用/断点续跑的前提。

## 2. 进度口径(用户三连纠正后的定稿)

用户心智模型(必须遵守):**总任务数各记录相同(=工作流完整规模),只有已完成数不同**。

- 每条执行记录只认**自己执行时间窗**内的日志/会话——共享工作目录下绝不显示别的执行的数字。
- 总量固定 = 最初完整 DAG 规模(全会话最大值),不随续跑缩小;已完成 = 总量 − 本会话结束时剩余。
  续跑会话的 "N of M" 里 M 只是剩余任务数,直接显示会让进度"倒退"——必须归一到总量。
- 展示三元组:`已完成/总量 · 当前规则名` + 百分比;DAG 构建期显示"准备中"而非干等 0%。
- snakemake:每次启动一个会话日志 `.snakemake/log/<时间戳>.log`,各记自己的 "X of Y steps (Z%) done"
  与规则行;按记录起止时间窗匹配会话↔记录。解析正则与窗口算法见 `references/progress-parsing.md`。
- 结构化进度(progress.jsonl / logger 插件事件)优先于文本解析;文本解析是兜底。
- **数据展示要逐条记录精确**;聚合/归一口径先跟用户对齐心智模型,自作主张会被逐条点名。

## 3. 回调契约要点

- 执行 id/令牌/回调地址经环境变量下发;**命名以接口文档为单一来源,全链路统一,不加兼容别名**
  (用户:"都是程序互相通信,不存在错误输出"——拼错变量名=静默不装回调,还被包装成"对方没接")。
- 幂等:重复回报不覆盖既有终态;失败重试安全;错误码放 body(平台惯例 HTTP 恒 200 + body.code)。
- 回调 URL 若是 `127.0.0.1`,执行进程必须在宿主机网络空间(nsenter `-n`,见
  docker-container-host-access skill 的双症状坑)。

## 4. 排障顺序(状态不同步类问题)

1. 三方对时间线:DB 记录状态/心跳 vs 进程实况(`pgrep -f`,**别用 ps aux 会截断长命令行**误判进程已退)
   vs 产物最后写入时间。
2. 回调到没到:后端日志找"执行回调"关键词;没到就看执行端日志的 arm/send 痕迹
   ("not armed" = 环境变量没读到;"dropped after N attempts" = 网络不通)。
3. 显示滞后先分清是"定案宽限"还是"页面没刷新"(列表页无自动轮询是常见假象)。
4. 定案宽限到期后仍未定案 → 查探测线程是否被陈旧结论/异常卡住(日志关键词"保持运行待定案")。

## 5. 派发命令与资源参数核验(2026-11-17 实测)

**设计原则(用户纠正定稿)**:平台拼执行命令**不传资源类硬编码参数**(线程数/内存),
资源探测归执行框架自身——执行框架最新版已自动探测(实测:sched affinity→cgroup 配额→
os.cpu_count,留 2 核、封顶 256,日志打 `cores auto: N (host X, cpus=N)`)。
要限流才显式传参,显式值优先于自动探测。用户纠正原话:"你不要额外传递线程参数"。
平台曾写死 `-t 16`/`-t 8`,与框架自动探测口径冲突,已移除。

取证路径(核验"实际派发了什么命令/框架实际拿到多少资源"):
- **派发命令本体**:worker 任务状态 JSON `/data/tasks/<taskId>.json`(容器内路径;
  宿主机对应 volume 目录 root-only 读不了,worker 容器内可能无 python3——
  `docker exec <worker> cat` 出来到本地解析)。command 字段即 worker 实际执行的整条命令。
- **运行日志**:命令字符串里 `>> "..."` 的重定向目标就是权威日志路径(勿硬编码输出根目录,
  它可能可配置)。框架的资源探测行(`cores auto: N`)和下游工具实际命令行都在这里。
- **状态核验闭环**:取消后三查——平台状态回读 CANCELLED + 任务 JSON 状态 + 宿主机
  `ps`/`pgrep` 无残留进程。三者一致才算真杀。

可复用探针:`scripts/exec-bridge-e2e-probe.py`(自签 admin JWT 触发执行→核对派发命令→
查日志探测行→取消并三查,python3.6 兼容;`ssh <host> 'python3 - <pipeline_id> [user_id] [keep]' <
exec-bridge-e2e-probe.py` 运行,keep 可跳过取消让分析真跑)。

两个坑:
1. **查 `-t` 线程参数必须先剥 nsenter 前缀**:命令包裹层 `nsenter -t 1 -m -u -i -p -n` 的
   `-t 1` 是目标 PID 不是线程数,naive grep `-t` 全是假阳性。
2. **验证型探测跑完即取消**:自动探测会拿满核数(实测 158/160),放任不管就是拿整机
   跑几小时真分析;验证目的一达成就 cancel(流水线目录按分析复用,下次真跑可增量续跑)。
