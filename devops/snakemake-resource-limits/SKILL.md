---
name: snakemake-resource-limits
description: Use when Snakemake limits fail to bind or IO load is high.
tags: [snakemake, resources, io, scheduling, diagnosis]
related_skills: [snakemake-config-modification, snakemake-run-triage, transfer-throughput-diagnosis]
version: 1.0.0
author: hermes-curator
license: MIT
metadata:
  hermes:
    tags: [snakemake, resources, io, scheduling, diagnosis]
    related_skills: [snakemake-config-modification, snakemake-run-triage, transfer-throughput-diagnosis]
---

# Snakemake 命名资源限流与负载验证

## When to Use

- 接线或修改 `--resources` 命名资源限流（mem_mb、io 带宽预算等）后验证其生效
- 限流看似没生效：并发数与预算不符、磁盘仍被压满
- 需要对比两次 run 的真实磁盘/IO 负载或给性能变化归因

## 1. 命名资源只按名字配对（接线必核对）

`--resources NAME=N` 只约束在 `resources:` 里请求**同名** NAME 的 job。名字不一致（例如 job 消耗 `io_bandwidth_mb_s` 而全局池叫 `disk_bandwidth_budget_mb_s`）= 约束静默失效，无任何警告，运行表现一切正常但并发不受限。改完限流接线第一件事：把 `--resources` 的名字与 job 侧 `resources:` 的名字逐字对照。

- `--default-resources NAME=1` 是未声明 job 的地板权重，不是上限。
- 声明值 ≥ 全局池的 job 永远凑不齐调度条件（假死）：注入声明时必须 clamp 到预算内。
- 打包约束只决定“多少 job 同时跑”；单 job 实际用量超出声明值不受惩罚（设计如此）。

## 2. 验证约束真的绑定：最小并发重叠用例

scratch 里建 4 个 job × 声明权重 w，shell 每个事件写一行：

```
'echo "$(date +%s.%N) start {i}" >> events.tsv; sleep 5; echo "$(date +%s.%N) end {i}" >> events.tsv; touch {output}'
```

同一 Snakefile 跑两遍：疑似接线 vs 修正后接线，解析 events 算最大重叠并发。预期 = floor(N×w/budget)。每事件单条 `echo` 追加一行（拆成 `date` 和 `echo` 两次追加，并发下会交错成乱序）。用例不过就不要相信任何接线改动已生效。

## 3. 真实磁盘负载：sar 历史 + iostat

- 历史（跨 run 对比的唯一可靠来源）：`sar -dp -f /var/log/sysstat/saNN -s HH:MM:00 -e HH:MM:00`。设备行列序：time tps rkB/s wkB/s dkB/s areq-sz aqu-sz await %util DEV。按 run 时间窗切片，逐设备比 avg/p90/max 吞吐与 %util。
- 实时：`iostat -dx <dev> 5 N`。
- 禁用 snakemake benchmark 的 io_in/io_out 衡量磁盘负载：那是进程级 read_bytes/write_bytes，不含 page cache，常比真实盘流量低几个数量级，只能反映直读直写。

## 4. 归因纪律：先排除数据路径混杂

把负载下降归功于限流/调度改动之前，先排除路径变化：tmp 与输出目录是否换了设备（`df /tmp` vs `df <outdir>`；sar 分设备对比两段 run 窗口）。tmp 搬到 NVMe 能让数据盘彻底安静，与调度无关。并发数对比要求同口径：同阶段（如都是比对高发段）、同输入规模，否则差异是数据不是机制。

## 5. 历史并发回溯的坑

`.snakemake/metadata` 的 starttime/endtime 大量出现负时长，不可用于重建并发时间线；用回执/log 时间戳或采样 pgrep 数进程。规则内峰值并发 ≠ 全局峰值并发。
