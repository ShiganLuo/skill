---
name: linux-wifi-driver-triage
description: Use when Linux fails to recognize a WiFi or network card.
version: 1.0.0
author: hermes (luosg profile)
license: MIT
tags: [linux, hardware, wifi, pci, dkms, kernel]
related_skills: [debugging]
---

# Linux WiFi 驱动诊断与 out-of-tree 驱动安全安装

## When to Use

- 插入无线/网卡后系统不识别（无 wlan 接口、lspci 显示无名设备）
- 需要为未进主线的芯片查找并安装第三方驱动
- 加载驱动后系统死机/panic，需要清理与排查

## 诊断流程

1. `lspci -nn | grep -i -E 'network|wireless'` 拿 `vendor:device` ID。未识别的卡只显示 `Device [a69c:8d80]`（无名字）。
2. 确认驱动绑定：`lspci -nnk -s XX:00.0` 无 "Kernel driver in use"，或 `/sys/bus/pci/devices/0000:XX:00.0/driver` 不存在 = 无驱动认领。
3. 罕见厂商 ID 不在 pci.ids 里。在线查证用 GitHub issues 搜索（`api.github.com/search/issues?q="vendor:device"`），无需认证；GitHub code search 需要认证，别浪费尝试。
4. 先分清 USB 还是 PCIe：`lsusb` 无无线设备 + `lspci` 有 Network controller = PCIe 卡。USB 版和 PCIe 版驱动不通用（AIC8800D80 就分 USB/PCIE 两套源码树）。
5. 选驱动仓库核对三件事：README 声明的验证平台/内核版本、`modinfo xxx.ko | grep alias` 是否含你的 device ID、vermagic 匹配 `uname -r`。

## 编译与安装

6. 依赖：`build-essential dkms linux-headers-$(uname -r)`；`mokutil --sb-state` 先查 Secure Boot（开着则未签名模块拒载）。
7. 先以普通用户 `make -C /lib/modules/$(uname -r)/build M=<dir>` 编译验证，再走 DKMS：`dkms add <dir>` → `dkms build -m X -v V -k $(uname -r)` → `dkms install ...`。
8. 验证加载：`lspci -nnk -d <id>` 看 Kernel driver in use；`ip -br link` 看新接口；`journalctl -b -k` 看 firmware 请求。

## ⚠️ 硬 panic 事故教训（2026-10-13，luosg-Super-Server，双路 Xeon 8380）

9. **安装脚本里永远不要 modprobe 未验证的 out-of-tree 驱动**。加载即触发最危险的 probe 路径；该机 probe aic8800D80_fdrv 数秒内硬锁死整机。安装和加载必须分成两个脚本，加载前人工确认。
10. **装完模块立刻上保险丝**：`/etc/modprobe.d/blacklist-X.conf` 写 `blacklist X` + `install X /bin/false`，杜绝重启/热插拔自动加载坏模块形成 panic 循环。
11. **内核 panic 不留任何磁盘日志**（环形缓冲来不及落盘；ext4 默认 5 秒提交，最后几秒写入全丢）。现场重建靠文件证据：`/var/lib/dkms`、`/lib/modules/.../updates/dkms/` 里 0 字节文件 + 目录 mtime = 精确死亡时点。
12. panic 后"自动重启"多半是 BMC OS watchdog 硬复位（`panic_timeout=0` 时内核不会自重启），不要误判为内核行为。
13. 高风险加载前先装 `kdump-tools` + 内核参数 `crashkernel=256M`，否则每次 panic 都拿不到现场。有 IPMI 的机器用 BMC SEL/SoL 抓硬件级事件。
14. 清理坏 DKMS 注册：`dkms remove -m X -v V --all || true` 后 `rm -rf /var/lib/dkms/X`，再 `depmod -a`。崩溃残留的 0 字节树会让后续 dkms status 报 conf 错误。
15. 同一厂商 SDK 常被多方重新封装（上游 Debian 打包、卡厂官方 zip、第三方 fork），代码和固件基本同源——用 md5sum 对比固件、diff 对比源码，比看 README 描述可靠。找"别的驱动"往往是找到"同一代码的不同补丁组合"。
16. 第三方 fork 自加的"修复"（BAR0 手工恢复、强制开 PCI_COMMAND_SERR/PARITY、提前 set_master）本身就是 panic 嫌疑：正常分配好的 BAR 不需要恢复，SERR 在双路服务器上可能触发 NMI。优先测试上游/厂商标准 probe 路径，再逐个叠加第三方改动。

## 本机相关状态（luosg-Super-Server）

- 卡：`a69c:8d80` = AIC8800D80 Wi-Fi6（DERAPID AX900 PCIe 卡），PCI 17:00.0
- 驱动源码：`~/src/AIC8800D80-PCIe-Linux-Driver`（neoabneo fork，上游 radxa-pkg/aic8800，仅单平台验证）
- 结论：加载即 panic，已停用。处理脚本在同目录：disable-aic8800.sh（清理+保险丝）/ install-wifi.sh（只装不加载）/ load-aic8800.sh（手动加载，危险）
