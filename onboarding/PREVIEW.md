# Home Butler v0.1.1 开发者预览 · 首次使用

**个人及家庭非商业使用永久免费。商业使用需事先另获书面授权。** [使用许可](../LICENSE) · [商业授权](../COMMERCIAL.md) · [第三方说明](../NOTICE.md) · [安全问题](../SECURITY.md)

macOS 或 Linux，Python 3.9+，仅限单个受信系统账号。请先核实来源及 SHA-256，在新目录解压，保留整个解压目录。从包含 onboarding 的目录运行以下命令。

```sh
sh onboarding/hb init
sh onboarding/hb list
sh onboarding/hb status
```

**首次选择**　输入 1 优先检查本机 HA，缺少时尝试用本地 Docker 安装。输入 2 只查已有实例。直接回车跳过。非交互环境默认跳过，明确选择 `init --ha existing` 才做页面检查。只体验 Core 可运行 `init --ha skip`。

**米家**　交互式 init 选 1 时，HA 与 Core 并行准备。仅在新建容器和全新卷时下载[小米官方集成 v0.5.0](https://github.com/XiaoMi/ha_xiaomi_home/releases/tag/v0.5.0)，校验 SHA-256 后放入 HA。仅供个人在 HA 内使用，请先阅读[小米说明和许可](https://github.com/XiaoMi/ha_xiaomi_home)。已有 HA 不会被改写，缺少该集成时请按小米说明安装并重启 HA。

品牌提示选 1 可在家庭主机等待 HA 并打开米家配置。首次由本人创建 HA 账号、确认风险与地区，登录只在 account.xiaomi.com 完成。回到 HA 选择家庭并提交。如首次设置后未返回配置，运行 `sh onboarding/hb bind xiaomi --open`。已有 HA 可先用 `sh onboarding/hb init --ha existing` 检测。HA 页面响应不代表集成加载完成或账号已绑定。

自动打开小米登录链接需要当前 Python 隔离环境可用 Playwright 和 Chromium 或 Chrome。可先运行 `python3 -m venv .venv`、`. .venv/bin/activate`、`python3 -m pip install playwright` 和 `python3 -m playwright install chromium`。辅助窗口前十分钟只跟随本机 HA 米家配置中的指定官方链接，不填写表单。该窗口将 homeassistant.local 指向本机，完成前请保留窗口。无此依赖时用系统浏览器进入 HA，手动点登录链接，需自行确认 homeassistant.local:8123 指向自己的 HA，无法访问时停止授权。

手机助手可运行 `sh onboarding/hb bind xiaomi` 返回引导。云电脑无法用本机地址访问家中 HA。仅在手机能访问既有家庭 HA 及其小米回调地址时使用 My Home Assistant 链接。不要公开 HA 端口或把验证码、令牌和授权链接发给助手。品牌选择仅保存在本机，`bound: false` 表示本程序未验证绑定。

第一条结果来自虚拟家庭，四台模拟设备里只有书房灯亮。先用 list、read 体验查询。后台准备 HA 时运行 `sh onboarding/hb watch` 查看阶段变化，退出查看不会停止后台任务。安装包内也保留原版 `sh skills/home-butler/scripts/install.sh demo`，单次离线体验无需安装，不写入用户目录。

**HA 的范围**　只检查本机 http://127.0.0.1:8123 的页面。新装需受信的本地 Docker 环境，可能下载数 GB 镜像，创建容器 home-butler-ha 和卷 home-butler-ha-config。仅映射本机端口，HA 可独立联网或发现设备。镜像拉取等待上限 240 秒，页面等待约 100 秒。失败后先用 `sh onboarding/hb ha existing` 复查，需重试安装时运行 `sh onboarding/hb ha install` 并由本人确认。冲突时不覆盖已有实例。status 展示最近一次检查，不能证明当前在线。准备页面成功后请本人完成开户与配置。Core 不会同步真实设备。

**使用助手**　将支持本机标准输入输出的 MCP 客户端配置为命令 `/bin/sh`，参数为解压目录下 onboarding/hb 的绝对路径和 `mcp`。不要让助手代替你确认安装 HA、统计、反馈、回访或权限变更。[原版 Core 数据说明](../skills/home-butler/references/owner.md)中的离线范围仅适用于 Core。选择 HA 安装、启用统计或提交反馈时，新入口可按相应选择联网。

## 可选统计与反馈

默认没有统计接收方。仅在你已核实接收方、用途与保留政策并同意的情况下使用。将下方 URL 替换为受信服务根地址，仅支持 HTTPS 或本机 127.0.0.1 回环测试。分享、发送反馈、同意邮件回访分别选择。终端确认仅用于防误触，同账号程序仍可访问本地数据。

- 首次安装时可用 `sh onboarding/hb init --share URL`，也能以后用 `sh onboarding/hb stats on URL`。仅在本人键入 YES 后启用，不补传历史。仅分享随机实例标识、UTC 日期、安装结果、首次模拟体验和 HA 结果及耗时、查询与模拟操作和打开反馈的活跃日。不收集命令、设备内容、户型图、令牌和邮箱。接收方能看到来源 IP。仅新入口参与统计。
- 运行 `sh onboarding/hb feedback URL`，选择类别并输入最多 500 字，预览后键入 SEND 才提交。无须参与统计。反馈不带统计标识。只在另行选择回访时填写联系邮箱。请勿在正文提供私人数据。通过 `sh onboarding/hb withdraw 回执号` 撤回该条反馈和联系信息。
- `sh onboarding/hb stats off` 立即停记并请求删除使用数据，已提交反馈需单独撤回。断网时状态会保留待删回执，联网后重试相应的关闭或撤回命令。统计队列只重试近 30 个 UTC 日期内的至多 100 条事件，可用 `sh onboarding/hb stats sync` 立即重试。服务端保留删除凭据摘要防止重投。
- `sh onboarding/hb uninstall` 停止统计、请求删除统计并卸载 Core。保留 Core 数据、HA、容器和卷。反馈确认撤回且无待删回执后，按需移除本机 ~/.home-butler-preview 目录。若此前移除该目录，将失去本机撤回凭据。状态和凭据保存在本机私有目录，未加密。
