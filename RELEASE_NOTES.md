# Hovimi v0.1.1 · 开发者预览

新安装后可选择米家、已有 HA 或虚拟家庭。在家庭主机执行 `sh onboarding/hb init`，选择 1 后后台准备 HA，仅向全新配置卷安装校验过的小米官方集成。再次选择 1 即可等待并打开米家配置。本人确认风险、地区后，配置 Playwright 与浏览器可自动打开小米登录，否则请点击 HA 中的登录链接。授权后请回到 HA 选择家庭。

已验证隔离容器写入及模拟浏览器跳转。真实账号回调和灵光手机端尚待实测，云电脑本机地址无法连接家庭 HA。详见 [首次使用](https://github.com/Elon-Jiang/Hovimi/blob/v0.1.1/onboarding/PREVIEW.md)。

「虚拟家庭里哪些灯还亮着？」从这个问题开始，你可以离线查询四台模拟设备，给助手设置操作权限，批准或拒绝修改，再检查模拟结果。

**本次发布面向 macOS 和 Linux，需 Python 3.9+ 和 `sh`。** 无需模型密钥，也无需安装 Home Assistant（HA）。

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

结果里的 `"lights_on": ["书房"]` 表示只有虚拟书房灯亮着。这个演示不写入用户目录。想继续试用，可执行 `sh onboarding/hb init --ha skip` 安装 Core，再运行 `sh onboarding/hb list`。

## 试用范围

- 支持本地命令行和 MCP。设备操作限于模拟环境，手动导入的快照只读。豆包、灵光、ChatGPT 等平台尚未完成接入验证。
- 可选检查本机 HA 页面，或由本人确认后通过本地 Docker 准备 HA。页面就绪后由本人设置账号。Core 尚未验证绑定、真实设备控制或后台巡查。
- 使用统计默认关闭，反馈和邮件回访另行确认。未提供公开接收服务。卸载 Core 会保留本地数据和 HA 资源，撤回步骤见预览包中的 `README.md`。

源码公开，采用 **Home Butler 非商业许可 1.0**。个人及家庭非商业使用永久免费，包括使用自费助手或云主机。嵌入销售、付费部署、收费托管等商业用途须另获书面授权。详见源码包中的 `LICENSE` 和 `COMMERCIAL.md`。

## English

Verify `home-butler-preview.zip` against a trusted copy of `SHA256SUMS`. Unpack it and run the two commands above on macOS or Linux with Python 3.9+ and `sh`. The offline demo runs without installation. Only the simulated study light is on. For source, builds and tests, choose `home-butler-source.zip`.

This preview supports simulated actions and read-only snapshots. Optional Home Assistant setup checks the local web page. There is no live device control, Core account sync or hosted monitoring. Usage sharing is off by default. Personal and household noncommercial use is permanently free under the included license. Commercial use requires separate written permission.
