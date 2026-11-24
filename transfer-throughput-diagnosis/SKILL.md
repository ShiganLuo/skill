---
name: transfer-throughput-diagnosis
version: 1.0
license: MIT
description: "Use when rsync is slow; isolate disk vs network bottleneck."
metadata:
  hermes:
    tags: [network, rsync, ssh, performance, troubleshooting, diagnostics, linux]
    related_skills: [rsync-file-sync, linux-system-administration, debugging]
tags: [network, rsync, ssh, performance, troubleshooting, diagnostics, linux]
related_skills: [rsync-file-sync, linux-system-administration, debugging]
author: curator
---

# Transfer Throughput Diagnosis

## When to Use

- rsync / scp / sftp / cp-over-ssh "上传非常慢"、"速度远低于预期"
- "我记得以前速度非常快的"（回归型变慢）
- 传输长时间"没动静"（先证明它真的没动，再谈原因）
- 传输慢的同时用户报"目标机上 X 也报错"（伴生症状，见 Pitfalls）

## Core Concept

**吞吐 = min(源盘读速, 网络路径吞吐, 目标盘写速)**。凭直觉把"慢"归因给某一个环节是最常见的错误——三个环节各自实测，报告**绑定环节 + 它的实测数字**，不给定性猜测。

```
源盘读速 ──┐
网络路径 ──┼──> rsync 实测速率（取最小值）
目标盘写 ──┘
```

## Step 0 — 它真的在传吗？

用进程自己的 IO 计数器采样，不要看进度条：

```bash
P=$(pgrep -n -f "^rsync ")
a=$(awk '/^rchar/{print $2}' /proc/$P/io); sleep 60
b=$(awk '/^rchar/{print $2}' /proc/$P/io)
echo "rate: $(( (b-a)/1024/1024/60 )) MB/s"
```

远端对照（rsync 双进程各查一次）：

```bash
ssh <host> 'pgrep -f "rsync --server" | while read p; do
  echo PID=$p etime=$(ps -o etime= -p $p); head -4 /proc/$p/io; done'
# rchar ≈ 已收字节, wchar ≈ 已写字节, wchar/etime = 端到端真实速率
```

**目标目录"还没建出来"不等于没在传**：源带尾斜杠时内容直接并入已存在的目标目录，不产生新的顶层目录——先看远端 rsync 的 wchar 再下结论。

## Step 1 — 源盘读速

```bash
dd if=<目录内任一大文件> of=/dev/null bs=1M count=300 2>&1 | tail -1
```

源盘（外置 USB/exFAT/NAS）慢是独立瓶颈；快则排除，继续 Step 2。

## Step 2 — 网络路径上限（绕开两端磁盘）

```bash
timeout 120 dd if=/dev/zero bs=1M count=500 | timeout 120 ssh <host> 'cat > /dev/null'
# 超时未完 => 上限 < 500/120 ≈ 4.2 MB/s
```

注意：正在跑的传输会抢同一条链路，测得的是**含竞争的下限**，不是空闲净上限。

## Step 3 — 链路质量（解释 Step 2 为什么低）

```bash
ping -c 20 <host>                        # 内网预期 <5ms、0% 丢包
ip -br link                              # 有线口 NO-CARRIER = 网线没插，流量实际全走 WiFi
iw dev <iface> link                      # 频段/信号/协商速率
iw dev <iface> get power_save            # on 会压大流量吞吐
nmcli -f SSID,FREQ,SIGNAL dev wifi list --rescan no   # 同信道拥塞
```

## Step 4 — 目标盘写速

```bash
iostat -x 2 3 | grep -E "Device|<dev>"   # 第二个块才是稳态
ps -eo pid,%cpu,etime,args --sort=-%cpu | head -15   # 谁在打盘
cat /proc/loadavg; vmstat 2 3            # wa = iowait
```

`%util≈100` + `await` 数十~数百 ms + `aqu-sz` 非零 = 饱和。打盘的常是用户自己的长跑分析任务（samtools/track builder），不是传输本身。

## Interpretation Table

| 观测 | 绑定环节 | 常见原因 / 动作 |
|---|---|---|
| 网络测试超时 + ping 丢包/高 RTT | 网络 | 有线 NO-CARRIER（插网线）、2.4G 同信道拥塞、`set power_save off` |
| iostat `%util≈100` + await 高 | 目标盘 | 找打盘进程；等它跑完/renice/ionice/换目标盘 |
| 源 dd 慢 | 源盘 | USB exFAT/NAS 上限，换文件/挂载方式复测 |
| 两端都快、传输仍慢 | 协议开销 | `-z` 压已压缩数据（fq.gz/bam）白烧 CPU；LAN 用 `-W`；加 `--partial` |
| rchar 涨、wchar 不涨 | 目标写路径 | 目标盘或权限，看远端 rsync stderr |
| 都正常但 ETA 巨大 | 就是数据量 | remaining/rate 算出 ETA，直接说出口 |

## 回归清单（"以前非常快"按序排查）

1. 有线网卡变 `NO-CARRIER`（网线松了/口坏了）→ 流量静默改走 WiFi —— **最常见**
2. 目标机新增了长跑任务打满磁盘
3. WiFi 省电模式在休眠/重启后被打开
4. AP 换了信道/频段，或同信道邻居变多

## Pitfalls

- **症状位置 ≠ 故障位置**：用户报"在那块盘上启动 X 也会报错"时，先复现启动**并 grep 日志里的 ERROR 原文**再归因。本次案例中"启动报错"实为 API 429 配额耗尽 + 磁盘饱和导致的工具超时，与启动本身无关。
- **不要只测一端就下结论**：三个环节必须都拿到数字才能说"瓶颈是 X"。
- **`strace -p` 对普通用户通常被 yama ptrace_scope 拦**（Operation not permitted），别反复重试；`/proc/<pid>/fd`（看当前打开哪个文件）+ IO 计数器足够回答"卡在哪"。
- **iostat `%util` 单独不构成证据**（多队列盘会虚高）：必须配合 `await`、`aqu-sz`、`vmstat wa` 一起读。
- **两个测试的 timeout 要成对**：`dd | ssh` 只 timeout 一边，本地 dd 会往死管道里继续写。
- **先隔离再修**：没测完三个环节前不动手改配置（对应 debugging 的 Iron Law）。

## 报告格式

按用户偏好的技术解释结构交付：核心概念（min 链）→ 编号因果链（**每步带实测数字**：1 MB/s、10% 丢包、99.95% util）→ 修复建议**按预期收益排序**（插网线 > 关省电 > 等打盘任务结束）→ 一段自查命令让用户可复验。改不动的（拔插网线、杀用户任务）列为建议，不代做。

## Worked Example

完整实测案例（153G rsync 只有 1 MB/s 的三重根因排查）见 `references/worked-example-153g-rsync.md`。
