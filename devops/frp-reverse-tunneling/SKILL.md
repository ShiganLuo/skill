---
name: frp-reverse-tunneling
description: "Use when exposing intranet services with frp tunnels."
version: "1.0"
author: "curator"
license: "MIT"
tags: [frp, frpc, frps, reverse-tunnel, nginx, intranet, aliyun, tunnel-exposure]
metadata:
  hermes:
    tags: [frp, tunnel, nginx, intranet, networking]
    related_skills: [docker-networking-on-cloud, docker-ssh-tunnel-networking]
---

# frp 反向隧道与公网暴露(内网服务 → 公网网关)

## When to Use

- 把内网服务器的服务暴露到公网域名(frpc/frps 已有或要新建)
- frp 隧道异常:外部连不上、kex 阶段断开、frps 崩溃循环、代理反复掉线重注册
- nginx 回源指向 frp 落点端口:504/全站挂、上游 connect 挂起、配置覆盖事故
- 评估/验证隧道落点端口的公网暴露面

场景:内网服务器(frpc 侧,出站连公网网关)把本地服务映射到公网服务器(frps 侧),
公网经 nginx 反代 + TLS 对外。实测环境:lv_zheda frpc → aliyun frps(0.71.0,**Docker 容器**
`bioplatform/frps:0.71.0` 本地自建镜像;宿主机 `frps.service` 是 inactive(dead) 残留,
别被它误导,看 `docker ps`/`docker logs frps`),nginx-proxy 容器回源。Pitfalls 多为
2026-10-29/11-13 实锤,见各条标注。

## 拓扑要点

```
公网用户 --HTTPS--> nginx-proxy(网关,容器) --内网端口--> frps 落点(127.0.0.1/桥网关)
frpc(内网,出站)  <=====TCP 隧道(established,双向)=====> frps
```

- frps/frpc 是**出站反向连接**:内网 NAT 后也能用;frpc 断线会自动重连(frps 侧代理
  掉线-重注册,~10s 恢复),frps 重启则所有代理暂时下线等 frpc 重连。
- 两种代理类型:`type="tcp"`(要 remotePort,落点端口绑 0.0.0.0)与 http/https vhost
  (按 Host 头路由,无需 remotePort)。

## 隧道断连排查:frps/frpc 进程都活着,外部却 refused(2026-11-13 实锤)

按层取证,别一上来就动 frp 配置——本节案例的根因是**校园网关(Panabit)认证过期,
把 frpc 侧所有外网流量劫持**,frp 本身无辜。网关认证协议细节+自动重登脚本实现见
`references/panabit-portal-auth.md`;可直接复用的双网关保活脚本(探测离线→自动重登,
挂 cron 免人工)见 `templates/campus_auth.sh`(含 `--selftest` 加密自检)。

1. **frps 侧时间线**(容器 frps:`docker logs frps`):`client login info` / `new proxy`
   / `proxy closing` 三类行定位断点。案例:22:35 注册 6 代理成功 → 22:38 全部
   `proxy closing`,之后只剩外部扫描器噪音 → 断的是 frpc 侧,不是 frps。
   token 是否漂移:两侧 token 各 `md5sum` 对比(不打印明文)。
2. **frpc 侧症状是金标准**:`journalctl -u frpc` 若反复
   `connect to server error: connection write timeout`——TCP 握手通、**数据写不出**
   → 中间设备(认证网关/DPI)劫持,不是网络断、不是 token。对照:报
   `dial tcp ... i/o timeout` 才是纯网络不通。
3. **决定性测试**:frpc 侧 curl 任意外网 HTTP 端点,302 跳认证门户即实锤
   (Panabit → `oauth2.panabit.com:8080`,Location 带 clientmac;Dr.COM → eportal)。
   同机 curl `https://example.com` 返回 000 而 DNS 正常 = 同一信号。
4. **对照组**:内网直连该机(如 VPN 到 172.29.x)通 = 机器没挂,只有出口被拦。
   有条件就直接登机验证,别隔着间接探(用户明确偏好直接登录检验)。
5. **恢复**:门户重登后 frpc 每 30s 重连循环会自动回归,零操作。验证三件套:
   frpc 日志 `start proxy success` × N、frps 侧落点端口重新 LISTEN、外部 ssh 实连。
   **长期免人工**:把 `templates/campus_auth.sh` 挂 cron(*/5,在线零输出),
   网关认证过期后 5min 内自动重登,frpc 随后自愈(lv_zheda 已部署实测)。
6. 网关劫持特征全集:同机 ping 大小包全丢(100%)但 TCP 握手通;写测试进内核缓冲
   即"成功"(假阳性,只证明进了 send buffer);外部第三方节点探测(check-host.net)
   同样 refused = 全局劫持而非本地路由。

## 间歇性不稳(非断连,2026-11-19 实锤)

症状:frps/frpc 都活着、代理全注册、外部实连也有通的时候,但用户体验"连接不上/不稳"。
两签名:(1) frpc 日志成片 `StartWorkConn contains error: work connection pool is full,
discarding` = 瞬时连接 churn 超过工作连接池,个别连接被丢(对照:写超时/dial 超时才是
断连,见上节);(2) 对外暴露的 ssh 落点(如 20221)被扫描器持续爆破(某 IP 每 ~20s
刷一次 `get a user connection`)加剧 churn。
诊断收尾:外部 banner/SSH 握手实测能通 = 隧道本体正常,属轻微不稳而非故障。此时
只给结论 + 可选缓解建议(frpc 调大 workConnectionPoolSize、换高位端口/防火墙挡扫描器),
**勿擅自实施**——用户明确说"就是有点不稳定"即接受现状。

## Pitfalls(全部实锤)

- **"本机 loopback 通、公网 refused" 不是防火墙,先查 docker-proxy 假阳性**
  (2026-11-13 实锤,差点误判 iptables):frps 容器化 + `-p 20221:20221` 时,
  host 上 `ss -tln` 看到的 0.0.0.0:20221 是 **docker-proxy**;它对任何入站 TCP
  **先完成三次握手**(于是 loopback 探测 `bash /dev/tcp` 显示 OK)再试图连容器后端
  ——frps 只在 frpc 注册代理后才在容器内监听远程端口,没有 frpc 时后端无人听,
  外部连接走 iptables DNAT 直达容器被 RST = "Connection refused"。
  **真相在容器内**:`docker exec frps netstat -tln` 只有 7000 没有 20221 才是
  "代理未注册",而不是主机防火墙问题。
- **隧道断连时 ping 测毫无信息量**:认证网关劫持下大小包 100% 丢但 TCP 握手照通,
  ping 结果无法区分"网关拦截"与"ICMP 被墙";诊断只看 frpc 错误文本(写超时 vs
  dial 超时)+ 门户 302 探测,不要用 ping/MTU 测试下结论。
- **frps `proxyBindAddr` 是全局配置,作用于所有 tcp 代理,没有按代理粒度的绑定**。
  想"web 落点只给本机、ssh 落点照常对外"做不到——设 127.0.0.1 会把 ssh 隧道一起锁进
  回环(外部 SSH 断线),且 nginx 容器(桥网络)也够不着隧道口。隔离要靠别的手段:
  容器化 frps(见下节)或主机防火墙。
- **TOML 里 IP 字面量必须加引号**:`proxyBindAddr = 127.0.0.1` → toml float 解析炸
  (`float can have at most one decimal point`)→ frps 起不来 → systemd auto-restart
  崩溃循环。写 `"127.0.0.1"`。
- **ssh 隧道 "kex_exchange_identification: Connection closed by remote host"**:
  TCP 能连上但无 SSH banner = frpc 转发的 localPort 上不是 sshd(端口搬家/服务没起)。
  极具迷惑性:frps 日志仍显示代理在线并"get a user connection"。诊断顺序:先在 frpc 侧
  `ss -tlnp | grep sshd` 核对 sshd 真实端口(别按习惯 grep `:22`——sshd 可能改过端口,
  lv_zheda 实际是 20225,grep :22 会得空并误判"sshd 没起";端口以 `sshd_config` 的
  `Port` 行为准),再看 frpc.toml 的 localPort。
- **容器化 frps 是 docker 网络受限主机上的标准解**(网关主机"容器→宿主机 INPUT 被拦"
  见 docker-networking-on-cloud 的 CRITICAL FINDING,本 skill 实测独立复现:
  容器→网关 IP 全端口超时,外网→宿主机端口照通):frps 以容器跑在**业务 docker 网络**里,
  nginx 以容器名直连 `frps:port`(容器→容器路径,永远畅通);web 落点端口**不 publish**
  → 公网物理上碰不到;仅 publish 控制口(7000)和需要对外的端口(如 ssh 隧道口)。
  frpc 配置零改动(还是连 公网IP:7000)。
- **镜像源拉不到 fatedier/frp 时本地构建**:宿主机/frpc 侧现成的 frps 是 Go 静态二进制,
  `FROM alpine + COPY frps /usr/local/bin/frps + ENTRYPOINT ["frps"]` 即成镜像
  (registry-mirror 对该镜像 403、hub 无对应版本 tag 时的已验证退路)。
- **隧道落点端口的暴露面必须设计时讲清并从公网实测**:tcp+remotePort 绑 0.0.0.0,
  若安全组放行高位端口,web 服务就明文裸奔、绕过 nginx TLS(实测可从公网直接 connect)。
  收尾必测:从网关**外部** vantage 直连落点端口,必须失败才合格。
- **三视角分层测,任一层的通/不通都不能外推**:公网(本机 curl 域名)/ 网关宿主机
  (--resolve 到 127.0.0.1)/ 网关容器(bash /dev/tcp 到网关 IP)。本次每层都出过
  独立假象(宿主机回环通 ≠ 容器可达 ≠ 公网可达)。
  容器内差分测端口:`timeout 4 bash -c 'exec 3<>/dev/tcp/<ip>/<port>' && echo OK`
  (bash /dev/tcp 对**被静默丢弃**的端口会挂满等待,必须逐端口包 timeout)。
  取退出码要紧跟探测命令——中间插 `echo` 会吃掉 `$?`(本次 `probe; echo; echo exit=$?`
  量到的是 echo 的 0,差点误判 banner 空返回=成功)。

## nginx 回源隧道的配置纪律

- **上游 connect 被静默丢弃会饿死整个 nginx**:SYN 丢弃(非 RST)时每请求占 worker
  `proxy_connect_timeout`(默认 60s),accept 饿死 → **所有 vhost 全黑,连 TLS 都无响应**
  (连带无关站点一起挂)。隧道型 upstream 一律加 `proxy_connect_timeout 5s` 快败。
- SSE/AI 流式经 `/api/...` 时外层 nginx 必须 `proxy_buffering off` + 大
  `proxy_read_timeout`(3600s),否则长回复被掐。
- **覆盖线上配置文件前必须与线上版本 diff**:`wc -c` 对比仓库副本即可发现分叉
  (案例:线上 5562B 含其他站点的 server 块,仓库 3162B 陈旧,整文件覆盖=误删三站点配置)。
  正确流程:拉线上全文 → 本地最小 diff → 备份 `.bak-<用途>` → 推回 → `nginx -t` → reload。
- **日志签名 "server: X ... host: Y"(X≠Y) = 请求落进了默认 server 块**:某站点配置
  被删/缺失时,其流量会被 default_server 兜住转发到错误上游——这是"误删配置"的第一现场证据。
- reload 后旧 worker 会带着挂起连接存活(直到各自超时),复测要等排干(~60s),
  期间的失败不代表新配置没生效。

## 收尾验证清单(公网暴露类改动)

1. 全部受影响域名:title 正确 + SPA 回退 200 + 关键 API 探针。
2. 隧道附带修复项(如 SSH 口)从外部 vantage 实连。
3. **落点端口从公网直连必须失败**(telnet/nc 外部测)。
4. 无关站点逐个回归(共享 nginx 的其他域名)。
