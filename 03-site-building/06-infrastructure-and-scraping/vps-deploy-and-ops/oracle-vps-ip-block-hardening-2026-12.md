---
title: Oracle Cloud VPS 抗 IP 封锁与失联加固 SOP（代理收敛 / Tailscale / 备用 IP / 串口控制台）
created: 2026-12-29
updated: 2026-12-29
last_verified: 2026-12-29
category: 独立站与建站 / 基础设施与爬虫 / 运维部署
tags: [VPS, OracleCloud, Tailscale, sing-box, 抗封锁, 应急入口]
cross_refs:
  - 03-site-building/06-infrastructure-and-scraping/vps-deploy-and-ops/infra-notes.md
  - 03-site-building/06-infrastructure-and-scraping/vps-deploy-and-ops/gefeisites-legacy-migration-playbook.md
source: Hermes 会话产出（2026-12-29，Oracle 凤凰城实例加固实操）
---

# Oracle Cloud VPS 抗 IP 封锁与失联加固 SOP

> 目标：把「服务器公网 IP 被墙 / 云账号异常」从"失联事故"降级为"切换动作"。核心思路是**收敛代理指纹 + 多留一条不依赖公网 IP 的管理通道 + 备好可切换的 IP 与串口救援**。

## 0. 先分清两种风险

| 风险 | 触发 | 后果 | 应对 |
|---|---|---|---|
| GFW 封 IP / 端口 | 全加密随机流量的协议特征、UDP 特征、大流量/连接数异常、敏感时期、同段邻居滥用 | 国内到该 IP 的入站全部不可达 | 只留 Reality；Tailscale 兜底；备用预留 IP 可换绑 |
| 云厂商封号 / 终止实例 | 滥用（公开分享节点、BT、扫描、垃圾、被投诉） | 机器没了 | 不公开分享；PAYG 账号；定期异地备份 |

## 1. 代理侧收敛（降低指纹暴露）

- **只留 VLESS + Reality 入站**（主力 TCP 443、备用 TCP 8443 换 SNI）；**下线 Hysteria2（UDP）与 Shadowsocks 2022（TCP）**——后两者一个靠 UDP 特征、一个靠全加密随机流量特征，更容易被识别。
- 系统防火墙最小化：`iptables` 只放行 22/tcp、443/tcp、8443/tcp；改完 `netfilter-persistent save` 持久化。
- 客户端配置同步删掉下线的节点（`clash-mihomo.yaml`、`nodes-links.txt`、`README.md`），改前留 `.bak`。
- 使用纪律：只自己用不分享、不跑 BT/大文件满速下载、不频繁切国家、不拿它测速刷流量。

## 2. 不依赖公网 IP 的管理通道

- **Tailscale**（WireGuard mesh）：服务器 `tailscale up --hostname=<host>`，浏览器打开登录链接授权（别用微信内置浏览器，Google 登录会报"此浏览器或应用可能不安全"；可换 Chrome/Safari 或选其他登录方式/用 auth key）。客户端拿到 `100.x.y.z` 内网地址，SSH/Orca 走 tailnet。直连优先（STUN/NAT 打洞），打不通才走 DERP（境内到境外 443，端到端加密，客户端只看到密文）；空闲内存约 40MB。
- **保留公网 SSH 22 端口**作为第二条路（不关闭），等 tailnet 稳定后再考虑收紧。
- **串口控制台（OCI Instance Console Connection）**：最后一道门。Oracle 可能拒绝 Ed25519 公钥，用 RSA 4096 生成专用密钥；在 OCI 控制台创建控制台连接并粘贴公钥，详情页给出的 `ssh -o ProxyCommand=...` 命令就是紧急入口（走 Oracle 控制台域名，不依赖服务器 IP）。
  - ⚠️ 串口进入 Linux 仍需**本地账号密码**：云镜像默认 `ubuntu`/`root` 密码是锁定状态（`passwd -S` 显示 `L`），要先 `sudo passwd ubuntu` 设一个本地密码，否则串口停在 login 进不去。
  - 设本地密码不影响 SSH 安全（`PasswordAuthentication no`、`PermitRootLogin without-password`，公网与 tailnet SSH 仍只认密钥）。

## 3. 备用公网 IP（换绑预案）

- 在 OCI「预留的公网 IP」里多预留一个**未绑定**的备用 IP（用完即删，闲置可能少量计费）。
- 被封时：实例 → 附加的 VNIC → IPv4 → 编辑公网 IP → 换成备用 IP（不用重启）。
- ⚠️ **不要用 stop/start 换临时 IP**：A1 实例在热门区域可能因容量不足起不来。

## 4. 失联后哪些服务还在

| 服务 | 是否依赖别人连你 IP | 结论 |
|---|---|---|
| Hermes（Telegram / 微信） | 否：服务器**主动外连**官方 API（长轮询），你经平台服务器收发 | IP 被封照常可用 |
| Orca Remote Server | 否（走 Cloudflare Tunnel 域名时） | 不受 IP 影响；也可改走 tailnet |
| SSH / 网页 / 任何入站服务 | 是 | 需 tailnet、串口或备用 IP |

## 5. 变更即验证清单

- [ ] `sing-box check` 通过、`systemctl is-active sing-box`、`ss -tlnp` 只剩 443/8443
- [ ] `iptables -S INPUT` 只放行 22/443/8443；`grep 8388|8443 /etc/iptables/rules.v4` 无旧规则
- [ ] 客户端配置已删 Hy2/SS 并重新导入
- [ ] `tailscale status` 有 100.x 地址；手机/电脑可 `ssh ubuntu@100.x`
- [ ] 备用预留 IP 存在且未绑定；串口连接 Active；`passwd -S ubuntu` 显示 `P`
- [ ] 改前备份：`/etc/sing-box/config.json.bak-<date>`、`proxy/*.bak`
