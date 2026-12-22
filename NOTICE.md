# Home Butler · 权利与第三方说明

本发布物的自有代码、说明与合成示例依 [Home Butler 非商业许可 1.0](LICENSE) 提供。权利归相应作者及权利人所有。修改或再分发时请按许可保留声明。项目采用自定义许可，未采用 Apache-2.0、MIT 或 PolyForm 作为自有代码的授权文本。

| 组件 | 发布边界 |
|---|---|
| Home Butler Core、启动脚本、技能说明 | 随预览包及源码包提供。使用系统 shell 和 Python 标准库，不附带 Python 运行时 |
| 本机统计接收端、汇总页生成器、测试及构建脚本 | 仅随源码包提供。接收端通过 Python 标准库使用系统 SQLite，未捆绑真实数据 |
| Docker 和 Home Assistant | 均未随包分发。本人选择本机安装路径后，程序可以调用本地 Docker，从上游拉取固定摘要的 HA 镜像。其代码、镜像与依赖以各自条款为准。参见 [HA Core 许可](https://github.com/home-assistant/core/blob/dev/LICENSE.md) 和 [Docker 条款](https://www.docker.com/legal/) |
| 厂商与 AI 平台 | 不附带厂商集成、账号、OAuth 应用身份、模型或密钥。支持协议不代表厂商认证、合作、平台收录或授予接口使用权 |

源代码目录中构建的离线 Core ZIP 仅供内部组装。公开分发请使用包含本许可与声明的完整发布包。Home Assistant、Docker 等名称仅用于标识相应产品。第三方权利人不为本项目背书。

Third-party software, services, trademarks and accounts are governed separately. No Home Assistant image, vendor integration or model is bundled. Preserve this notice and the license when sharing copies.
