# Panabit 网关认证协议(校园网关劫持恢复/自动保活用)

2026-11-13 从 lv_zheda 实际门户(oauth2.panabit.com:8080)逆出,JS 为混淆 CryptoJS。
交付脚本:lv_zheda:/data/16T/luosg/workflow/Omics/src/download/campus_auth.sh
——双网关(自动识别 Panabit / <UNIV> Dr.COM eportal),凭据存 ~/.campus_auth(600),
`--selftest` 内置加密向量,cron `*/5 * * * *` 保活(在线零输出)。协议细节对任何
Panabit 门户通用。

## 认证流程(浏览器 paui_ajax 的等价 curl)

1. 未认证时任意外网 HTTP 请求被 302 到
   `http://oauth2.panabit.com:8080/?wlanuserip=<本机ip>&clientip=<ip>&wlanacname=Panabit&clientmac=<mac>&paip=<网关>&vlan=...`
2. `GET /api?route=portal&action=load_portal_conf&ip=&vlan=&mac=&device=pc`
   → JSON,`data.policy.auth1` 即登录的 `auth_type` 值(实例为 `"panabit"`;
   `policy_logic=1`、`after_success=1`)。**auth_type 必须动态取,不能写死**。
3. 登录(参数全在 URL query,POST 体只放 `u8name=<用户名>`):
   ```
   POST /api?route=webauth&action=user_login&auth_type=<policy.auth1>&ip=<ip>&mac=<mac>\
       &code=<aes_hex("")>&username=<明文用户名>&password=<aes_hex(密码)>&remember_me=0
   Content-Type: application/x-www-form-urlencoded; charset=GB2312
   body: u8name=<用户名>
   ```
4. 状态查询:`GET /api?route=webauth&action=query_auth_stat&scene_str=&ip=<ip>&type=<auth_type>`,
   `data.stat != 0` 为已在线(load_portal_conf 返回 `code==200` 也是"MAC 已认证")。
   该门户无 logout 动作(全量 action 只有:user_login/query_auth_stat/load_portal_conf/
   get_verify_code/local_account_getcode/sms_send_code/load_license)。

## 响应语义(坑在编码与状态码)

- 响应 JSON 的 msg 是 **GB2312**!直接 `json.load` 吃原始字节会因非法 UTF-8 抛异常,
  连 code 都解析不出(表现为 code=?)。必须先 `iconv -f GB2312 -t UTF-8 -c` 转码
  再解析(-c 丢弃坏字节,管道里永不失败)。
- `code==1` + msg="您的设备已经登录" = **已在线,是成功**,不是错误——保活脚本把
  它误判为失败会空报警。msg 含"已经登录/已在线/在线"一律按成功。
- `code==0` 成功;`code==3` 是锁定倒计时(`data.left`)。网关 policy 含
  max_error/block_time——保活脚本必须做**失败冷却**(连败 3 次停 30min),
  否则密码错时 cron 每 5min 撞一次会把账号锁死。

## 密码加密:pa_aes_encode(已与真实 crypto.js 逐向量比对通过)

AES-128-**ECB** + **ZeroPadding**(注意:16 字节整倍数时**不追加**填充块,
空串→空串),输出 **hex 小写**。密钥 `Panabit@1024_key`(混淆数组 _0x345c[0x54])。

bash 等价实现(OpenSSL;hex 输出用 `od` 不用 `xxd`,目标机未必装 xxd):

```bash
pa_aes_encode() {
    local text="$1" len pad
    [ -z "$text" ] && { printf ''; return; }
    len=$(printf '%s' "$text" | wc -c)
    pad=$(( (16 - len % 16) % 16 ))
    { printf '%s' "$text"; [ "$pad" -gt 0 ] && head -c "$pad" /dev/zero; } \
      | openssl enc -aes-128-ecb -K 50616e6162697440313032345f6b6579 -nosalt -nopad 2>/dev/null \
      | od -An -v -tx1 | tr -d ' \n'
}
```

测试向量(真实 crypto.js 生成;**向量里不得放真实密码**——脚本要进 git,
自检向量用 'abc123'/'test123' 这类假口令):
'' → '' | 'a' → de285293616f1c8a2076a0cd414f8a96 | 'abc123' → 3d11e715432e1241bc898117ac10f436 |
'0123456789abcdef' → 4df3ecca30e3dba54e58653e1cdf71d2 |
'0123456789abcdefX' → 4df3ecca30e3dba54e58653e1cdf71d2d9771221ee3eb6e7fb45fbcb19767dd5 |
'test123' → 6eb3a89ef9d2dc25886c5c34f560eb3e

## 保活脚本要点(campus_auth.sh 已实现)

- 双网关自动识别:未认证时抓 HTTP 302 Location——含 panabit → Panabit 分支;
  含 eportal/netauth → Dr.COM 分支;无劫持(已在线)默认 Panabit(PA_PORTAL 可覆盖)。
- cron 模式(check):在线零输出(只记状态翻转行);离线才登录,登录后复测探针。
- 状态文件 ~/.campus_auth.state **单点写入**(fails/last/state 三键);append 式
  追加会出现同键多行,sed 取值漂移。
- 参数解析同时认 `--login` 和位置词 `login`(用户两种都会敲)。
- 探针双 URL(baidu+qq)防单站 200 抖动误报在线。

## 测试手法(闭环不必等认证真的过期)

- `PROBE_URL=http://10.255.255.1:9 campus_auth.sh check` 用死主机模拟探针失败,
  强制走"离线→识别网关→真实登录"全路径,门户真实收包即验证加密/参数正确。
  脚本内置 PROBE_URL 环境变量就是为这个测试开的口子。
- cron 日志空 ≠ cron 没跑(健康时本就静默):验证触发看
  `journalctl -u cron | grep campus_auth` 的 `CRON[...] CMD` 行。

## 逆向手法(任何混淆门户通用)

- 门户页引 `assert/portal.js|page.js|panabit.js|crypto.js`;`grep -n "action" portal.js`
  找 API 面(user_login/query_auth_stat/load_portal_conf/get_verify_code)。
- 混淆 CryptoJS 的密钥在 `pa_aes_encode` 的 `enc.Utf8.parse(_0x500d('0x54'))`,
  0x54 是字符串数组下标——**python 重新解析数组第 0x54 项**即得明文密钥,不用逐层反混淆。
- 校验实现等价性:把 crypto.js 丢进 node `vm` 沙箱(window/self/globalThis 指沙箱),
  调 `pa_aes_encode` 出向量,再与自己的实现比对。目标机没 node 就在本机跑。
  注意混淆文件直接 `node -e eval(...)` 会撞 UMD 分支炸掉,必须 vm.createContext 沙箱。

## 已知坑

- 空验证码 `code` 也要加密后传(pa_aes_encode('')='')。`get_verify_code` 接口
  可能返回 `{"code":1,"msg":"调用失败"}`(未开验证码)——别拿它当加密自检的探针,
  用 node 沙箱向量比对代替。
- 该网关按 **MAC** 认证(clientmac 进 302 URL 与登录参数),换网卡 MAC 需重新认证。
- 认证会过期(实测 11-12 22:38 过期)→ 所有外网被劫持 → frpc "connection write
  timeout"。恢复只需门户重登,frpc 30s 重连循环自愈(见 frp-reverse-tunneling
  "隧道断连排查")。lv_zheda 已挂 campus_auth.sh cron 保活,过期后 5min 内自动重登。
