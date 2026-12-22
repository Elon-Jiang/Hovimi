# Hovimi v0.1.2 · 开发者预览

## 这版有什么变化

- 在家庭主机运行 `sh onboarding/hb init`，本人确认后，通用 Home Assistant（HA）与 Core 并行准备。等待中可以先查接入方式或体验虚拟家庭。
- 用 `sh onboarding/hb integrations` 浏览 30 个品牌或生态的 32 条路径，包含待核项。用 `sh onboarding/hb plan gree yeelight` 比较多项，用 `sh onboarding/hb bind gree` 选择一条。示例 ID 可替换成清单返回的路径 ID。
- 可打开的内置集成由本人继续在 HA 中配置。独立插件按清单提供自装说明或暂停。预览包不会额外下载安装第三方插件，不代替用户登录或同意条款。
- 助手可按本轮能力返回按钮、链接或文字。手机要能访问家庭 HA，云电脑无法替用户访问家中网络。

**升级提醒**　v0.1.1 用户请在新目录解压并改用新版脚本。已有 HA 配置、插件和数据会保留。清单仅供查找和选择，收录不代表兼容性验证、合作或商业授权。[首次使用](https://github.com/Elon-Jiang/Hovimi/blob/v0.1.2/onboarding/PREVIEW.md)

**本次发布面向 macOS 和 Linux，需 Python 3.9+ 和 `sh`。** 查目录和试用虚拟家庭无需模型密钥或 HA。

## 选择附件

| 文件 | 用途 |
| --- | --- |
| `home-butler-preview.zip` | 快速试用，含离线 Core、命令行、MCP 入口和助手说明 |
| `home-butler-source.zip` | 阅读源码、构建预览包、运行测试或自行试用本地统计和反馈服务 |
| `SHA256SUMS` | 核对以上两个压缩包的 SHA-256 |

从可信来源取得预览包和校验文件。在下载目录运行 `shasum -a 256 home-butler-preview.zip`，Linux 也可以用 `sha256sum home-butler-preview.zip`。确认与校验文件中同名条目一致后，解压到新目录。

```sh
cd home-butler-preview
sh skills/home-butler/scripts/install.sh demo
```

结果里的 `"lights_on": ["书房"]` 表示只有虚拟书房灯亮着。这个演示不写入用户目录。想继续试用，可执行 `sh onboarding/hb init --ha skip` 安装 Core，再运行 `sh onboarding/hb demo-list`。

## 试用范围

- 支持本地命令行和 MCP。设备操作限于模拟环境，手动导入的快照只读。豆包、灵光、ChatGPT 等平台尚未完成接入验证。
- 可选检查本机 HA 页面，或由本人确认后通过本地 Docker 准备 HA。页面就绪后由本人设置账号。Core 尚未验证绑定、真实设备控制或后台巡查。
- 使用统计默认关闭，反馈和邮件回访另行确认。未提供公开接收服务。卸载 Core 会保留本地数据和 HA 资源，撤回步骤见预览包中的 `README.md`。

源码公开，采用 **Home Butler 非商业许可 1.0**。个人及家庭非商业使用永久免费，包括使用自费助手或云主机。嵌入销售、付费部署、收费托管等商业用途须另获书面授权。详见源码包中的 `LICENSE` 和 `COMMERCIAL.md`。

## English

Verify `home-butler-preview.zip` against a trusted copy of `SHA256SUMS`. Unpack it and run the two commands above on macOS or Linux with Python 3.9+ and `sh`. The offline demo runs without installation. Only the simulated study light is on. For source, builds and tests, choose `home-butler-source.zip`.

This preview supports simulated actions and read-only snapshots. Home Assistant setup can run alongside Core installation. Browse setup guidance with `sh onboarding/hb integrations`. Hovimi does not preinstall third-party plugins or remove existing ones. There is no live device control, Core account sync or hosted monitoring. Usage sharing is off by default. Personal and household noncommercial use is permanently free under the included license. Commercial use requires separate written permission.
