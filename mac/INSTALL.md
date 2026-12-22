# Hovimi v0.1.3 · 家庭 Mac 安装试验版

[下载 Hovimi-mac.zip](https://github.com/Elon-Jiang/Hovimi/releases/download/v0.1.3/Hovimi-mac.zip) · [校验清单](https://github.com/Elon-Jiang/Hovimi/releases/download/v0.1.3/SHA256SUMS) · [手机交接文件](https://github.com/Elon-Jiang/Hovimi/releases/download/v0.1.3/Hovimi.html)

仅适用于本人信任的 Apple 芯片 Mac，需 macOS 15 或以上、联网、数 GB 空间和可用的登录钥匙串。无需预装 Python、Docker 或 Home Assistant。仅浏览说明不会安装。本版尚未签名或公证，若 macOS 拦截请停下核实，不要关闭系统保护。

## 在手机上发起

> 请按 https://raw.githubusercontent.com/Elon-Jiang/Hovimi/v0.1.3/mac/INSTALL.md 帮我在家里的 Mac 启动 Hovimi，只有云电脑就给我原包下载链接，创建和授权由我确认。

**助手只有云电脑，或无法确认执行位置时**，请直接返回上方原始 ZIP 的公开链接或原附件，说明“还未安装到家里的 Mac”。不要在云端执行安装，不要请求远程登录、密码或令牌。本人可以在自己的 Mac 打开链接，或从手机把原 ZIP 传给 Mac。下载的 Hovimi.html 是可选的离线交接页，内含相同的 ZIP。应用预览不支持分享时直接使用 ZIP。手机平台尚未实机验证。

**已获本人授权操作指定的家庭 Mac 时**，只在确认的目标机器上继续。不要仅凭操作系统、Python 或网络地址推断设备归属。本人明确要求安装后，从本页 GitHub Release 获取 Hovimi-mac.zip，核对 SHA-256，解压到新的空目录。只启动入口，保留系统提示，不代点确认或调用确认接口，不把终端输出、家庭信息或本机链接发到聊天。工具无法满足上述要求时只交付下载链接。

## 在 Mac 上继续

1. 取名为 `Hovimi-mac.zip` 的附件。GitHub 自动生成的 Source code 压缩包包含仓库文件，不能代替安装包。可用 `/usr/bin/shasum -a 256 Hovimi-mac.zip` 核对摘要，若不匹配请停止。

   `7aecea61ad9329fb87b4f4ff0f1cf2d0c808b3cf4a8252e21d3b6bcd86e677e1`

2. 用访达解压，在 Hovimi 文件夹双击 `Hovimi.command`。助手代启动时须遵循包内 `SKILL.md`，先在解压后的 Hovimi 目录核对 `/usr/bin/shasum -a 256 -c SHA256SUMS` 和执行权限，再直接运行 `./Hovimi.command`。不可提权或绕过系统限制。
3. 首次启动会下载私有 Python 和依赖，打开本机网页。本人点「同意并创建」后才准备独立虚拟机和 Home Assistant，创建一个空家庭。有现成家庭时选择「连接已有家庭」，由本人授权。设备配对、确认归属和助手权限分别进行。不要把本机端口公开到互联网。

仅供个人和家庭非商业自用，商业用途需另获书面授权。第三方软件与服务适用各自条款。授权连接可能具有账号对应的权限。安装器不附带厂商插件，不代替本人同意厂商协议。下载依赖会访问第三方上游。安装数据保留在本机，连接凭据使用 Mac 钥匙串。在网页中可断开连接。停止专用服务可在原目录执行 `./Hovimi.command --stop`，数据仍保留。不提供旧版自动迁移。

[自有软件许可](https://github.com/Elon-Jiang/Hovimi/blob/v0.1.3/LICENSE) · [第三方声明](https://github.com/Elon-Jiang/Hovimi/blob/v0.1.3/NOTICE.md) · [安全反馈](https://github.com/Elon-Jiang/Hovimi/security)
