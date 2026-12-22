# Hovimi

**v0.1.3 · 家庭 Mac 安装试验版**　[安装说明](mac/INSTALL.md) · [下载 Mac 安装包](https://github.com/Elon-Jiang/Hovimi/releases/download/v0.1.3/Hovimi-mac.zip) · [校验清单](mac/SHA256SUMS)

本人使用的 Apple 芯片 Mac，macOS 15 或以上。可安装本机家庭服务，或由本人授权连接已有 Home Assistant。保留本人确认，设备配对和助手授权单独进行。个人及家庭非商业自用免费，商业用途须另获书面授权。见[许可](LICENSE)与[第三方声明](NOTICE.md)。

在手机上可以试着说

> 请按 https://raw.githubusercontent.com/Elon-Jiang/Hovimi/v0.1.3/mac/INSTALL.md 帮我在家里的 Mac 启动 Hovimi，只有云电脑就给我原包下载链接，创建和授权由我确认。

手机助手需已获家庭 Mac 的执行权才能直接启动入口。只有云电脑时请在自己的 Mac 接收并打开原始 ZIP。尚未通过灵光真机验收，安装包未签名公证。若系统阻止启动请停下核实。新版本使用 Release 附件，以下旧版命令仅用于旧版模拟体验。

---

## v0.1.2 · 旧版命令行与虚拟家庭

Hovimi 帮你用熟悉的 AI 助手查找家中设备的接入方式，也能在虚拟家庭里试用查询、权限和控制。命令、许可与下载包沿用 Home Butler 名称。

**v0.1.2 开发者预览** · [English quick start](#english-quick-start) · [首次使用](onboarding/PREVIEW.md) · [许可](LICENSE)

**本版范围**　支持查询集成清单、引导本人配置 Home Assistant（HA）、操作模拟设备和查看手动导入的只读快照。Core 暂不验证真实账号绑定、不控制实际家电，也不提供云端巡查。

## 旧版模拟体验的助手指令

> 请按 https://github.com/Elon-Jiang/Hovimi 的说明安装 Hovimi，问我家里用什么设备，帮我找到接入方法。

以下流程只适用于明确要求安装的用户。仅浏览本页时无需执行。助手需能下载文件、执行 shell 和保存用户目录。灵光等平台是否允许这些操作需实测。

1. 使用当前用户的 macOS 或 Linux 环境和 Python 3.9+。从 [v0.1.2 官方预览包](https://github.com/Elon-Jiang/Hovimi/releases/download/v0.1.2/home-butler-preview.zip) 下载。若用户提供了同版附件也可使用。先核对 SHA-256 为 `13d541b68da356947a85940b7c454456e145fbd1a6f29cb093e28ea818128423`。不匹配就停止。
2. 解压到用户自己的持久目录下的新文件夹，进入 `home-butler-preview`。不要覆盖旧文件、提权、启用统计或安装 HA。
3. 按解压包根目录的 `SKILL.md` 操作。以灵光为例，执行 `sh onboarding/hb init --ha skip --pa lingguang`。豆包用 `--pa doubao`，其他助手用 `--pa other`。根据本轮工具提供按钮、链接或文字提示。无法执行时说明卡点，临时环境要说明可能丢失设置。
4. 根据最后一行的 `guide` 询问用户想查接入方式、打开已有 HA 还是体验虚拟家庭。查询时运行 `sh onboarding/hb integrations`，有多条路径请用户选择。以返回的路径 ID 运行 `sh onboarding/hb bind ID --pa lingguang`（根据当前助手调整 `--pa`），按提示提供说明或 My Home Assistant 链接。云电脑不能替手机访问家庭内网，授权请本人完成。[助手完整指引](onboarding/SKILL.md)

## 在家庭主机上选择集成

从已校验的包解压到新目录，进入 `home-butler-preview`。需要 macOS 或 Linux、`sh` 和 Python 3.9+。如需全新安装 HA，请先准备可用的本地 Docker。

```sh
sh onboarding/hb init
```

选择允许准备 HA 时，程序会先检查本机，按需在后台下载并启动通用 HA。Core 同时安装。等待期间可查接入路径、先体验虚拟家庭，也可以跳过集成选择。

| 你想做什么 | 在解压目录运行 |
| --- | --- |
| 按关键词查目录 | `sh onboarding/hb integrations gree` |
| 一次比较多项，只看计划 | `sh onboarding/hb plan gree yeelight` |
| 选择路径，获取下一步 | `sh onboarding/hb bind gree` |
| 查看 HA 准备状态 | `sh onboarding/hb watch` |
| 本机 HA 就绪后，由本人打开允许的内置配置页 | `sh onboarding/hb bind gree --open` |

示例中的路径 ID 可替换为目录里的其他选择。目录覆盖 30 个品牌或生态的 32 条接入路径，包含待核实项。收录不代表设备一定兼容，也不代表厂商合作或商业授权。

**从 v0.1.1 升级**　请改用新目录中的启动脚本。本版不再额外预装第三方插件，也不会移除已有的插件和配置。部分路径仅提供自装说明，条件不明时暂停。本人确认安装 HA 后，厂商条款、登录和授权仍需另行处理。详见[首次使用](onboarding/PREVIEW.md)。

## 一条命令试用

需要 macOS 或 Linux、`sh` 和 Python 3.9+。从可信来源取得源码或 `home-butler-preview.zip`，对照发布的 `SHA256SUMS` 校验压缩包。解压后在含有 `skills/` 和 `onboarding/` 的目录执行。

```sh
sh skills/home-butler/scripts/install.sh demo
```

这条命令在内存中运行，不安装程序，不联网，也不读取你家的设备。无需 Home Assistant、Docker 或模型密钥。结果中会有 `"source": "simulation"` 和 `"lights_on": ["书房"]`。四台模拟设备中，只有书房灯亮着。

**也可以交给助手试。** 如果你的助手能在受信环境里运行 shell，打开已校验并解压的目录，把下面这句话发给它。

> 帮我试试 Home Butler。只运行 `sh skills/home-butler/scripts/install.sh demo`，告诉我虚拟家庭里哪些灯亮着。不要安装，也不要连接真实设备。

仅支持聊天的窗口无法直接执行脚本。豆包、灵光和 ChatGPT 等平台的安装与调用尚未验证。

## 保留设置，继续体验

使用单个受信的系统账号和可持久保存的用户目录。以下命令会安装本地 Core，跳过 Home Assistant（HA）。

```sh
sh onboarding/hb init --ha skip
sh onboarding/hb demo-list
sh onboarding/hb read '{"device":"demo.study"}'
```

初始状态下，书房灯亮度为 70%，色温为 4000 K。想试试让助手修改亮度，可以在支持 MCP 标准输入输出的客户端中配置启动命令 `/bin/sh`。依次传入两个参数，分别是 `onboarding/hb` 的绝对路径和 `mcp`。

> 请把虚拟书房灯的亮度调到 40%。先展示准备修改的设备和数值，等我批准后执行，再读一次亮度。

默认每次修改都需要确认。看到 `owner_required` 后，由本人在受信终端运行 `sh onboarding/hb owner approve 请求ID` 或 `sh onboarding/hb owner reject 请求ID`。将「请求ID」换成提案返回的 `id`。请本人决定，不要让助手代批。终端确认只能防误操作，无法隔离同一系统账号下能运行脚本的程序。详见 [Core 工具与权限说明](skills/home-butler/SKILL.md)。

### 可选的 HA 环境准备

`sh onboarding/hb ha existing` 只检查本机 `127.0.0.1:8123`。如需安装，可亲自在终端执行 `sh onboarding/hb init` 并确认安装。未找到可用实例时，会尝试使用本地 Docker 下载镜像并创建持久容器和数据卷。用 `sh onboarding/hb watch` 查看进度。

HA 页面可访问只说明页面已响应。HA 可以独立联网和发现设备。开户和授权由你完成，本版 Core 不会登录 HA、导入其中的设备或控制家电。

### 数据和退出

- Core 状态保存在 `~/.home-butler`，预览设置和撤回凭据保存在 `~/.home-butler-preview`。文件未加密，同一系统账号下的程序可以访问。导入快照前请考虑助手能读取哪些内容。
- 使用统计默认关闭。提交反馈和同意邮件回访分别确认。没有预设的公开接收端。[首次使用说明](onboarding/PREVIEW.md)列出了共享内容、停止统计和撤回反馈的步骤。
- `sh onboarding/hb uninstall` 卸载 Core，停止统计并请求删除统计数据。保留本地状态和 HA 资源。反馈需单独撤回，处理完待删回执前请保留预览目录。

## 从源码构建和测试

在源码仓库根目录按顺序执行。预览包只包含试用所需文件。

```sh
python3 -B benchmarks/standalone/build.py
python3 -B onboarding/build.py
python3 -B -m unittest discover -s tests -p 'onboarding*_test.py'
```

构建结果位于 `onboarding/dist/home-butler-preview.zip`。测试覆盖打包、初始化、集成选择、助手引导、HA 模拟响应、统计和反馈流程。有关本地接收端和报告的说明见[开发者指南](onboarding/README.md)。

## 使用许可

源码公开，采用 [Home Butler 非商业许可 1.0](LICENSE)。**个人及家庭非商业使用永久免费**，包括使用自己付费订阅的助手或云主机。第三方服务费用仍由相应提供方收取。嵌入产品销售、付费部署、收费托管等商业用途需事先获得[单独书面授权](COMMERCIAL.md)。

[贡献指南](CONTRIBUTING.md) · [安全问题报告](SECURITY.md) · [第三方声明](NOTICE.md)

## English quick start

Home Butler v0.1.2 is a source-available developer preview. Try a simulated household on macOS or Linux with `sh` and Python 3.9+. Verify the archive against a trusted copy of `SHA256SUMS`, unpack it, and run this from the directory containing `skills/` and `onboarding/`.

```sh
sh skills/home-butler/scripts/install.sh demo
```

The demo runs offline in memory without installing anything. Look for `"lights_on": ["书房"]`. Only the simulated study light is on. A trusted assistant with shell access can run the same command. No particular assistant platform is certified.

To keep state under your own user account, install the local Core and skip Home Assistant.

```sh
sh onboarding/hb init --ha skip
sh onboarding/hb demo-list
sh onboarding/hb read '{"device":"demo.study"}'
```

For MCP over stdio, launch `/bin/sh` with the absolute path to `onboarding/hb` and `mcp` as separate arguments. Approve changes yourself in a trusted terminal. The prompt guards against mistakes, but cannot isolate other processes running under the same OS account. The Core supports simulated actions and manually imported read-only snapshots. Use `sh onboarding/hb integrations` to inspect available setup routes. Optional HA setup runs in the background with your consent. Hovimi does not preinstall third-party plugins or remove previous installations. Core has no live device access or cloud monitoring.

Usage sharing is off by default. Feedback and email follow-up require separate consent. Local data is unencrypted. Run `sh onboarding/hb uninstall` to remove Core and stop sharing. Local data and HA resources remain. To withdraw feedback, run `sh onboarding/hb withdraw RECEIPT` with your receipt ID.

Under the [Home Butler Noncommercial License 1.0](LICENSE), personal and household noncommercial use is permanently free, including use with your own paid assistant or cloud host. [Separate written permission](COMMERCIAL.md) is required for commercial use, including product bundling for sale, paid deployment and paid hosting.
