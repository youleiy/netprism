# NetPrism 使用指南

NetPrism 提供分流规则、策略组和 DNS 配置。你需要自备节点订阅，至少包含一个新加坡节点和一个美国节点。直接使用下表中的文件即可，无需安装 Python 或运行构建脚本。

| 设备 | 从 main 获取配置 | 放在哪里 |
| --- | --- | --- |
| Mac · Clash Verge Rev | [dns_config.yaml](https://raw.githubusercontent.com/youleiy/netprism/main/clash/dns_config.yaml) | 当前订阅的 DNS 覆写 → 高级 |
| Mac · Clash Verge Rev | [merge.yaml](https://raw.githubusercontent.com/youleiy/netprism/main/clash/merge.yaml) | 当前订阅的 Merge 扩展配置 |
| iPhone · Shadowrocket | [shadowrocket-ruleset.conf](https://raw.githubusercontent.com/youleiy/netprism/main/shadowrocket/shadowrocket-ruleset.conf) | 配置页，按 URL 下载或从文件导入 |

开始前，备份现有配置，记下当前选中的订阅和节点。订阅链接包含个人凭据，请勿提交到公开仓库。以下菜单名称可能随客户端版本略有变化。

## Mac 上配置 Clash Verge Rev

以下步骤按 Clash Verge Rev 2.5.5 及以上版本编写。两份 YAML 都依赖已有订阅，单独导入它们不会添加节点。

1. **导入节点。** 在「订阅」中添加服务商的订阅链接并启用。确认代理页能看到新加坡和美国节点。
2. **设置虚拟网卡。** 打开设置中的虚拟网卡（TUN）选项。堆栈选 `Mixed`，DNS 模式选 `Native`，DNS 劫持填 `any:53,tcp://any:53`。开启自动设置全局路由和自动选择流量出口接口，保存。若客户端提示需要服务模式，按提示完成安装。
3. **设置 DNS。** 打开当前订阅的「DNS 覆写」，切到「高级」，粘贴上表中 `dns_config.yaml` 的完整内容，保留开头的 `dns:`。保存并启用覆写。切换到另一份订阅时，需要为它单独设置。
4. **应用规则。** 打开当前订阅的扩展配置（Merge），粘贴 `merge.yaml` 的完整内容并保存。保留默认全局脚本。若已有自定义 Merge，先备份，避免丢失原有规则。
5. **启用分流。** 重新应用该订阅，开启虚拟网卡。在代理页选择「规则」，再按下文选择固定节点。

## iPhone 上配置 Shadowrocket

1. **导入节点。** 在首页点「+」，选择订阅类型，填写服务商提供的链接，保存并更新。确认节点列表已加载。
2. **下载配置。** 在「配置」页点「+」，粘贴下面的地址并下载。也可以用 Safari 将文件保存到「文件」后，从配置页导入。

   ```text
   https://raw.githubusercontent.com/youleiy/netprism/main/shadowrocket/shadowrocket-ruleset.conf
   ```

3. **选中配置。** 在配置列表中点刚下载的文件，选择「使用配置」，确认它是当前生效的配置。文件已包含手机端 DNS 设置，无需导入 Mac 的 YAML。
4. **启用分流。** 回到首页，把「全局路由」设为「配置」。打开连接开关，首次使用时按 iOS 提示允许添加 VPN 配置。
5. **选择节点。** 在策略组中选择下表的两个固定节点。若看不到策略组，先检查当前配置是否选中、全局路由是否为「配置」。

## 两端如何选择节点

在每台设备上分别选择一次。想让两端尽量保持相同出口，可选相同编号的节点。固定的是节点选择，公网 IP 仍可能由服务商调整。

| 策略组 | 建议操作 | 用途 |
| --- | --- | --- |
| `SG-FIXED` | 手动选一个可用的新加坡节点 | AI 和默认兜底 |
| `US-FIXED` | 手动选一个可用的美国节点 | 平台及商务服务 |
| `AI` | 保持 `SG-FIXED` | ChatGPT、Claude 等 |
| `PLATFORM` | 保持 `US-FIXED` | Google、YouTube、TikTok、LinkedIn、Microsoft、DocuSign 等 |
| `FALLBACK` | 默认 `SG-FIXED`，也可选 `GLOBAL-AUTO` 或 `US-FIXED` | 未匹配其他规则的流量 |
| `GLOBAL-AUTO` | 按需在 `FALLBACK` 中选用 | 使用时定期测速，自动选节点 |

两端优先匹配 `PLATFORM`，再匹配 `AI`。只调整 `FALLBACK` 不会改变 `AI` 和 `PLATFORM`。固定节点超时时，需在对应的固定组里手动换节点。

## 验证分流

打开客户端的连接记录或日志，在浏览器中新建连接并访问下列域名。按目标域名过滤记录，查看命中规则和实际出口。一个网页可能同时请求多个域名，请以对应域名的记录为准。

| 测试域名 | 预期路径 |
| --- | --- |
| `feishu.cn` 或 `zhizhenzhihe.com` | ChinaPartners → DIRECT |
| `appsflyer.com`、`adjust.com`、`singular.net` 及其子域名 | Business → PLATFORM → US-FIXED |
| `business.facebook.com`、`auth.meta.com`、`www.instagram.com` | Meta → PLATFORM → US-FIXED |
| `applovin.com`、`axon.ai`、`unity.com`、`unity3d.com` 及其子域名 | Business → PLATFORM → US-FIXED |
| `juro.com` 或 `docusign.com` | Business → PLATFORM → US-FIXED |
| `gemini.google.com`、`meta.ai`、`copilot.microsoft.com` | PLATFORM → US-FIXED |
| `chatgpt.com` 或 `claude.ai` | AI → SG-FIXED |
| `www.google.com` 或 `www.youtube.com` | PLATFORM → US-FIXED |

Mac 的海外 DNS 查询通过 SG-FIXED 发出，因此访问 Google 时可能同时看到走 SG-FIXED 的 DNS 请求和走 US-FIXED 的网页连接。Shadowrocket 将代理域名交给所选节点解析。判断网页出口时，查看网页域名对应的连接。

## 更新与恢复

- **只更新域名清单**。两端引用 [ChinaPartners.list](https://raw.githubusercontent.com/youleiy/netprism/main/rules/ChinaPartners.list) 和 [Business.list](https://raw.githubusercontent.com/youleiy/netprism/main/rules/Business.list)。Clash 每小时刷新这两份清单。使用 1.2.0 及以上版本的 Mac 自动部署程序时，程序还会在每次轮询时核对规则数量和缓存内容，按需刷新。Shadowrocket 可在客户端更新规则集。无需把清单当作订阅导入。
- **更新策略组、DNS 或规则顺序**。手动安装的用户需要重新应用上表中有变动的文件。已使用 [Mac 自动部署](../README.md#optional-macos-deployment) 的用户，若 iCloud 出现新版 `SR-vN.conf`，请在 iPhone 导入并选用新版。
- **固定组为空**。检查订阅是否更新成功，以及节点名称是否包含 `Singapore`、`新加坡`、`United States`、`美国` 等可识别的地区标记。
- **远程规则下载失败**。先在同一设备上打开两个清单链接，确认能看到 `DOMAIN-SUFFIX` 文本。若无法加载，先恢复可联网的旧配置，再重试更新。
- **恢复旧配置**。Mac 恢复备份的 Merge、DNS 覆写和原来的 TUN 设置，重新应用订阅。iPhone 在配置页重新选中旧文件，再断开并重新连接。
