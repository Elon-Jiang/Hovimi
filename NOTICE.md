# Home Butler · 权利与第三方说明

本发布物的自有代码、说明与合成示例依 [Home Butler 非商业许可 1.0](LICENSE) 提供。权利归相应作者及权利人所有。修改或再分发时请按许可保留声明。项目采用自定义许可，未采用 Apache-2.0、MIT 或 PolyForm 作为自有代码的授权文本。

## Hovimi 独立 Mac 试验包

此段适用于 Hovimi-mac.zip。下表描述较早的 Home Butler 预览版，两者安装流程不同。

- 随包提供自有程序、助手安装说明、依赖锁和构建后的网页。网页中包含 Three.js 和 Lucide 代码，版权与许可保存在 Core 内的 WEB-NOTICES.txt。
- 运行安装器将从 [Astral 的 CPython 发行文件](https://github.com/astral-sh/python-build-standalone/releases/tag/20260303) 与 [PyPI](https://pypi.org/) 获取私有 Python 3.12.13 和 34 个固定版本 wheel。安装时校验文件 SHA-256。第三方依赖保留各自的许可与版权信息。
- 仅在选择新建家庭并确认后，从 [Colima](https://github.com/abiosoft/colima/releases/tag/v0.10.3)、[Lima](https://github.com/lima-vm/lima/releases/tag/v2.3.1) 和 [Homebrew 的 Docker CLI 构建](https://formulae.brew.sh/formula/docker) 下载工具。Colima 准备 [Ubuntu 虚拟机](https://github.com/abiosoft/colima-core/releases/tag/v0.10.4)，虚拟机可能从 Ubuntu 软件源安装依赖。Docker 拉取固定摘要的 [Home Assistant Container](https://www.home-assistant.io/installation/linux/)。既有家庭连接不触发这些下载。下载站点会收到正常网络请求，网络失败可能阻止安装。
- 新建家庭使用 Hovimi 专用虚拟机。若预装的域名解析链接失效且内部网关与自动分配的 DNS 一致，安装器会使用虚拟机内的管理权限修复该链接。无需 Mac 管理员密码，不修改 Mac 或路由器的 DNS。
- 不随在线包附带运行时、虚拟机、容器镜像或厂商插件。仅供本人在可信的个人 Mac 试验。未获得任何第三方托管、商业转售、代理授权或平台分发资格的证明。不得将此试验视作相关许可。商业用途、镜像再分发与公开上线需另行核对。

## 原开发者预览版

| 组件 | 发布边界 |
|---|---|
| Home Butler Core、启动脚本、技能说明 | 随预览包及源码包提供。使用系统 shell 和 Python 标准库，不附带 Python 运行时 |
| 本机统计接收端、汇总页生成器、测试及构建脚本 | 仅随源码包提供。接收端通过 Python 标准库使用系统 SQLite，未捆绑真实数据 |
| Docker 和 Home Assistant | 均未随包分发。本人选择本机安装路径后，程序可以调用本地 Docker，从上游拉取固定摘要的 HA 镜像。其代码、镜像与依赖以各自条款为准。参见 [HA Core 许可](https://github.com/home-assistant/core/blob/dev/LICENSE.md) 和 [Docker 条款](https://www.docker.com/legal/) |
| 厂商与 AI 平台 | 不附带厂商集成、账号、OAuth 应用身份、模型或密钥。支持协议不代表厂商认证、合作、平台收录或授予接口使用权 |

源代码目录中构建的离线 Core ZIP 仅供内部组装。公开分发请使用包含本许可与声明的完整发布包。Home Assistant、Docker 等名称仅用于标识相应产品。第三方权利人不为本项目背书。

Third-party software, services, trademarks and accounts are governed separately. No Home Assistant image, vendor integration or model is bundled. Preserve this notice and the license when sharing copies.
