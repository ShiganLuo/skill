---
name: e2e-api-probing
description: "Use when writing server-side e2e API probe scripts."
version: "1.0"
author: "curator"
license: "MIT"
tags: [e2e, api, jwt, testing, probe]
related_skills: [bioplatform, dogfood]
metadata:
  hermes:
    tags: [e2e, api, jwt, testing, probe]
    related_skills: [bioplatform, dogfood]
---

# 服务端 e2e API 探针脚本

## When to Use

- 写 `/tmp/e2e_*.py` 之类脚本直接调 REST 接口做端到端验证(自签 token、断言、清理)时
- 排查探针脚本 401 / 提取字段为 None / 清理误删 / fixture 坏数据这类问题时
- 需要在无人值守环境(ssh 管道进服务器跑 python)批量验证接口链路时

不经浏览器、直接用脚本调 REST 接口做端到端验证的通用方法论。典型形态:
`/tmp/e2e_xxx.py` 经 `ssh <host> 'python3 /dev/stdin' < /tmp/e2e_xxx.py` 在服务器上跑,
自签 token 调管理接口、断言、SQL 清理。以下坑全部实测踩过(2026-11 bioplatform 系列)。

## 1. 脚本在哪里跑,命令就在哪里执行

- `ssh host 'python3 /dev/stdin' < script.py` = 脚本在**服务器端**执行。
- 脚本内 sh() 必须 `subprocess.run(cmd, shell=True, capture_output=True, text=True)` 本地执行;
  **再 ssh 一个别名进去会全落空**(服务器上没有你本地 ~/.ssh/config 的别名),
  症状:所有 shell 调用返回空串,下游 `split('\t')` 之类的解析诡异报错。
- sh() 不 strip 时,取密钥类输出必须显式 `.strip()`——尾换行混进签名材料就是 401。

## 2. 自签 JWT(有容器密钥时不碰真实密码)

- 密钥取用:`docker exec <backend> printenv JWT_SECRET`,汇报一律 [REDACTED]。
- **key 语义按 jjwt**(Spring 常见):合法 Base64 且解码 ≥32B → 用解码字节,否则 UTF-8 原文。
- claims 必须与后端解析器对齐,常见三件套:`sub=<username>`, `userId=<int>`, `tokenType:'ACCESS'`
  (缺 tokenType 的 token 会被当刷新令牌拒掉 → 401 "认证令牌无效")。
- 症状对照:401 Invalid signature = 密钥材料/算法/编码不对(strip、Base64 语义、HS256);
  401 令牌无效 = claims 不齐。

## 3. 响应信封先看一个再写提取代码

- 不同项目信封不同(`result` / `data` / 裸对象)。**先 curl 一个响应看清字段名**,
  再写批量提取——按猜的字段名提取会得到 None,再拼进 URL 就是
  `projectId=None` 400(掩盖了真正的上游错误)。
- 通用提取:`d = resp.get('result') or resp.get('data') or {}`。
- HTTPError 必须 catch 并打印响应体再 raise,否则只看到状态码瞎猜。

## 4. 清理纪律(血的教训)

- **e2e 清理只走 SQL 删 DB 行,绝不能走删除 API**——删除 API 会连带删真实物理文件/仓库数据。
- 失败现场保留(结果目录/日志留着排查),成功才删;清理脚本独立于主流程,finally 兜底。
- 测试 fixture 自己造(小 gzip fastq 等),别信仓库自带测试数据
  (见过 `TestSE1_2.fq.gz` 本身是坏 gzip → FastQC `java.io.EOFException`,浪费两轮排查)。
- 卷/stage 目录常是 root 属主,普通用户 mkdir/rm 会"权限不够"——用
  `docker exec <容器> mkdir -p ...` 以容器 root 建删。

## 5. 调试节奏

- 同一命令连败 2 次就换打法:先跑一个最小诊断(打印中间量/响应体),再改脚本重试;
  "改了脚本内容"不算重复,但要真改到可疑点。
- 引号地狱的出口:凡是经 shell 拼 JSON/多层引号失败的,改成脚本内纯 Python 生成文件
  (gzip/json 直接写盘),完全绕开 shell 引号。
- 断言分开列(执行状态/产物落盘/接口返回/进度),最后一行打 PASS/FAIL 总判,
  便于一眼定位过到哪一步。

## 6. 验证路径必须真实(手工等价物不算)

- **在 shell 里手工验证过的链路,不等于产品真实执行路径成立**。血例:回调接口手工 curl(宿主机 shell)全通,
  但真实派发的执行进程在**容器网络空间**里打 `127.0.0.1:8083` 被拒连——环境上下文(nsenter 没带 -n)不同。
  e2e 必须经产品的派发入口跑一单真实执行,再断言副作用。
- 重链路用"秒失败执行"验回调/终态:构造必败输入(坏 meta/未知 organism),几秒走完
  派发→执行端→回调→落库全流程,不跑重流程。
- 平台类接口常见 **HTTP 恒 200、错误在 body.code**(403/400/404 都是 200+body)——别用 HTTP 状态判成败,
  断言按 body.code + message;幂等语义(重复回报不覆盖终态)要单独断言一次。

## 与 bioplatform skill 的关系

bioplatform 项目专用细节(Omics 执行桥、模板导入、票据下载、e2e 判定串)在
`bioplatform` skill;本 skill 只管探针脚本方法论。两者互补不重复。
