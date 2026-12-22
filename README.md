# Hovimi

Hovimi 是本项目的仓库名。首版使用 Home Butler Core，命令、许可与下载包沿用 Home Butler 名称。

**v0.1.1 开发者预览** · [English quick start](#english-quick-start) · [首次使用](onboarding/PREVIEW.md) · [许可](LICENSE)

Home Butler 让你用熟悉的 AI 助手管理家里的设备。这个版本先给你一个**虚拟家庭**。你可以问「哪些灯还亮着？」，再试试「把书房灯调暗一点」，看看助手何时需要征得你的同意，以及执行后如何核对结果。

目前仅支持模拟操作和手动导入的只读快照。没有接入真实家庭、厂商账号或云端巡查服务。

## 给手机助手的一句话

> 请按 https://github.com/Elon-Jiang/Hovimi 的安装说明，在你的云电脑上安装 Hovimi，安装后问我要绑定哪个品牌，选米家时给我授权入口。

以下流程只适用于明确要求安装的用户。仅浏览本页时无需执行。助手需能下载文件、执行 shell 和保存用户目录。灵光等平台是否允许这些操作需实测。

1. 使用当前用户的 macOS 或 Linux 环境和 Python 3.9+。从 [v0.1.1 官方预览包](https://github.com/Elon-Jiang/Hovimi/releases/download/v0.1.1/home-butler-preview.zip) 下载。若用户提供了同版附件也可使用。先核对 SHA-256 为 `245d6fd744679e9e69efed1b2e6b3c3899be0df32c766b408190966220188a56`。不匹配就停止。
2. 解压到用户自己的持久目录下的新文件夹，进入 `home-butler-preview`。不要覆盖旧文件、提权、启用统计或安装 HA。
3. 执行 `sh onboarding/hb init --ha skip`。确认 Core 就绪，说明示例是模拟数据。主动问「你家用米家、已有 Home Assistant，还是先体验虚拟家庭？」不能执行就说明卡点，临时目录需说明可能丢失。
4. 选择米家时执行 `sh onboarding/hb bind xiaomi`，给出返回的 [继续米家授权](https://my.home-assistant.io/redirect/config_flow_start/?domain=xiaomi_home) 入口。手机需能访问已配置 Xiaomi Home 的家庭 HA 和回调地址。云电脑不能替手机访问家庭内网。没有 HA 时按下方步骤在家庭主机准备。其他选择执行 `sh onboarding/hb bind ha` 或 `sh onboarding/hb bind demo`。只在虚拟体验时运行 `sh onboarding/hb list` 并汇报模拟结果。

## 在家里接入米家

在有 Docker 的家庭主机执行 `sh onboarding/hb init`，选 1 允许后台安装 HA 和小米官方集成，再选 1 进入米家。已有 HA 只检查，缺少集成请按[小米官方说明](https://github.com/XiaoMi/ha_xiaomi_home)安装。首次请本人设置 HA、确认风险与地区。配置了 Playwright 和浏览器时自动打开小米官方登录页，否则请在 HA 中点击登录。登录后返回 HA 选家庭。详见[依赖及回调要求](onboarding/PREVIEW.md)。Core 暂不读取绑定结果和真实设备。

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
sh onboarding/hb list
sh onboarding/hb read '{"device":"demo.study"}'
```

初始状态下，书房灯亮度为 70%，色温为 4000 K。想试试让助手修改亮度，可以在支持 MCP 标准输入输出的客户端中配置启动命令 `/bin/sh`。依次传入两个参数，分别是 `onboarding/hb` 的绝对路径和 `mcp`。

> 请把虚拟书房灯的亮度调到 40%。先展示准备修改的设备和数值，等我批准后执行，再读一次亮度。

默认每次修改都需要确认。看到 `owner_required` 后，由本人在受信终端运行 `sh onboarding/hb owner approve 请求ID` 或 `sh onboarding/hb owner reject 请求ID`。将「请求ID」换成提案返回的 `id`。请本人决定，不要让助手代批。终端确认只能防误操作，无法隔离同一系统账号下能运行脚本的程序。详见 [Core 工具与权限说明](skills/home-butler/SKILL.md)。

### 可选的 HA 环境准备

`sh onboarding/hb ha existing` 只检查本机 `127.0.0.1:8123`。如需安装，可亲自在终端执行 `sh onboarding/hb init` 并选择 1。未找到可用实例时，会尝试使用本地 Docker 下载镜像并创建持久容器和数据卷。用 `sh onboarding/hb watch` 查看进度。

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

构建结果位于 `onboarding/dist/home-butler-preview.zip`。测试覆盖打包、初始化、HA 模拟响应、统计和反馈流程。有关本地接收端和报告的说明见[开发者指南](onboarding/README.md)。

## 使用许可

源码公开，采用 [Home Butler 非商业许可 1.0](LICENSE)。**个人及家庭非商业使用永久免费**，包括使用自己付费订阅的助手或云主机。第三方服务费用仍由相应提供方收取。嵌入产品销售、付费部署、收费托管等商业用途需事先获得[单独书面授权](COMMERCIAL.md)。

[贡献指南](CONTRIBUTING.md) · [安全问题报告](SECURITY.md) · [第三方声明](NOTICE.md)

## English quick start

Home Butler v0.1.1 is a source-available developer preview. Try a simulated household on macOS or Linux with `sh` and Python 3.9+. Verify the archive against a trusted copy of `SHA256SUMS`, unpack it, and run this from the directory containing `skills/` and `onboarding/`.

```sh
sh skills/home-butler/scripts/install.sh demo
```

The demo runs offline in memory without installing anything. Look for `"lights_on": ["书房"]`. Only the simulated study light is on. A trusted assistant with shell access can run the same command. No particular assistant platform is certified.

To keep state under your own user account, install the local Core and skip Home Assistant.

```sh
sh onboarding/hb init --ha skip
sh onboarding/hb list
sh onboarding/hb read '{"device":"demo.study"}'
```

For MCP over stdio, launch `/bin/sh` with the absolute path to `onboarding/hb` and `mcp` as separate arguments. Approve changes yourself in a trusted terminal. The prompt guards against mistakes, but cannot isolate other processes running under the same OS account. The Core supports simulated actions and manually imported read-only snapshots. Local setup can open Xiaomi Home configuration in HA. Core has no live device access or cloud monitoring.

Usage sharing is off by default. Feedback and email follow-up require separate consent. Local data is unencrypted. Run `sh onboarding/hb uninstall` to remove Core and stop sharing. Local data and HA resources remain. To withdraw feedback, run `sh onboarding/hb withdraw RECEIPT` with your receipt ID.

Under the [Home Butler Noncommercial License 1.0](LICENSE), personal and household noncommercial use is permanently free, including use with your own paid assistant or cloud host. [Separate written permission](COMMERCIAL.md) is required for commercial use, including product bundling for sale, paid deployment and paid hosting.
