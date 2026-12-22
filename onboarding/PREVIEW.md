# Hovimi v0.1.2 · 首次使用

**个人及家庭非商业使用永久免费。商业使用需事先另获书面授权。** [使用许可](../LICENSE) · [商业授权](../COMMERCIAL.md) · [第三方说明](../NOTICE.md) · [安全问题](../SECURITY.md)

## 在手机上试用

如果助手能读取解压包并执行命令，可以说「按包里的 SKILL.md 安装 Hovimi，帮我找家里设备的接入方法」。只想体验时，可以直接问「虚拟家庭有哪些灯亮着？」。助手会根据本轮可用工具展示按钮、链接或文字提示。手机端还没有完成独立实测。

云电脑只运行 Core 和查询向导。若收到 My Home Assistant 链接，请在能访问家庭主机的手机上确认目标实例，再由本人继续。不要把家庭服务端口开放到公网，也不要把密码、验证码、令牌或带授权参数的链接发给助手。当前版本不接收户型图自动回传，不操作真实设备。

## 在家庭主机上开始

需要 macOS 或 Linux、`sh`、Python 3.9+ 和单独的受信系统账号。核实来源和 SHA-256 后，解压到新目录，保留整个目录。在含 `onboarding/` 的目录执行。

```sh
sh onboarding/hb init
```

- **需要 Home Assistant（HA）**　本人选择允许安装后，程序先检查本机。缺少可用实例时，通过本地 Docker 在后台准备通用 HA，同时安装 Core。只想检测已有实例时选仅检查。
- **只试虚拟家庭**　可跳过 HA，或直接运行 `sh onboarding/hb init --ha skip`。首次结果来自模拟设备。运行 `sh onboarding/hb demo-list` 可查看四台设备，初始只有虚拟书房灯亮着。只想离线演示一次可用 `sh skills/home-butler/scripts/install.sh demo`，无需安装。
- **查看进度**　用 `sh onboarding/hb watch` 看后台进展，退出查看不会停止安装。`sh onboarding/hb status` 显示最近一次检查结果。非交互环境默认跳过 HA，在家庭主机可用 `sh onboarding/hb init --ha existing` 只检查已有实例。

## 选择集成

HA 准备期间可以先查接入方式，也可以稍后再选。清单覆盖 30 个品牌或生态的 32 条路径，含尚待核实的条目。请按型号、区域和账号条件判断是否适用。

```sh
sh onboarding/hb integrations
sh onboarding/hb integrations gree
sh onboarding/hb bind gree
```

第一条列出全部路径。第二条按关键词查找。第三条记下选择并返回下一步，示例中的 `gree` 是路径标识，可换成自己的选择。若同一品牌有多条路径，请明确具体路径。要一次比较多项，运行 `sh onboarding/hb plan gree yeelight`，只看步骤，不会安装或创建任务。已知选择时也可运行 `sh onboarding/hb init --ha skip --brand gree`，直接安装 Core 并看建议。

| 向导给出的建议 | 下一步 |
| --- | --- |
| HA 内置配置 | 等本机 HA 就绪后，由本人在家庭主机终端执行如 `sh onboarding/hb bind gree --open` 的命令，打开对应配置页。首次需先设置 HA 账号 |
| 个人自行安装 | 核对来源、许可和适用条件，符合要求时由本人在自己的 HA 中操作 |
| 暂停或待核实 | 当前不提供自动操作，可先体验虚拟家庭 |

本版不额外预装第三方插件，不会清除 v0.1.1 留下的集成或配置。确认安装 HA 只允许准备 HA。第三方条款、账号登录及授权均由本人决定。打开配置页不能证明授权完成。`bound: false` 表示 Hovimi 没有确认绑定结果。目录中的名称仅供查找，收录不代表厂商合作、设备兼容或已获商业授权。

## HA 与助手的访问范围

Hovimi 只检查本机 `127.0.0.1:8123` 页面。新装可能下载数 GB 镜像，创建容器 `home-butler-ha` 和配置卷 `home-butler-ha-config`，只映射本机端口。HA 可独立联网、发现设备。镜像拉取等待上限 240 秒，页面等待约 100 秒。若失败，先用 `sh onboarding/hb ha existing` 复查，需要重试安装时运行 `sh onboarding/hb ha install` 并由本人确认。冲突时不会覆盖已有实例。

如需本地 MCP，将支持标准输入输出的客户端配置为命令 `/bin/sh`，参数为解压目录下 `onboarding/hb` 的绝对路径和 `mcp`。不要让助手代替你确认安装 HA、统计、反馈、回访或权限变更。[原版 Core 数据说明](../skills/home-butler/references/owner.md)中的离线范围仅适用于 Core。选择 HA 安装、启用统计或提交反馈时，新入口可按相应选择联网。

## 可选统计与反馈

默认没有统计接收方。仅在你已核实接收方、用途与保留政策并同意的情况下使用。将下方 URL 替换为受信服务根地址，仅支持 HTTPS 或本机 127.0.0.1 回环测试。分享、发送反馈、同意邮件回访分别选择。终端确认仅用于防误触，同账号程序仍可访问本地数据。

- 首次安装时可用 `sh onboarding/hb init --share URL`，也能以后用 `sh onboarding/hb stats on URL`。仅在本人键入 YES 后启用，不补传历史。仅分享随机实例标识、UTC 日期、安装结果、首次模拟体验和 HA 结果及耗时、查询与模拟操作和打开反馈的活跃日。不收集命令、设备内容、户型图、令牌和邮箱。接收方能看到来源 IP。仅新入口参与统计。
- 运行 `sh onboarding/hb feedback URL`，选择类别并输入最多 500 字，预览后键入 SEND 才提交。无须参与统计。反馈不带统计标识。只在另行选择回访时填写联系邮箱。请勿在正文提供私人数据。通过 `sh onboarding/hb withdraw 回执号` 撤回该条反馈和联系信息。
- `sh onboarding/hb stats off` 立即停记并请求删除使用数据，已提交反馈需单独撤回。断网时状态会保留待删回执，联网后重试相应的关闭或撤回命令。统计队列只重试近 30 个 UTC 日期内的至多 100 条事件，可用 `sh onboarding/hb stats sync` 立即重试。服务端保留删除凭据摘要防止重投。
- `sh onboarding/hb uninstall` 停止统计、请求删除统计并卸载 Core。保留 Core 数据、HA、容器和卷。反馈确认撤回且无待删回执后，按需移除本机 ~/.home-butler-preview 目录。若此前移除该目录，将失去本机撤回凭据。状态和凭据保存在本机私有目录，未加密。
