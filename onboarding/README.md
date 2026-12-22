# 首次使用、统计与回访

[首次使用说明](PREVIEW.md) · [使用许可](../LICENSE) · [商业授权](../COMMERCIAL.md) · [第三方说明](../NOTICE.md)

个人及家庭非商业使用永久免费。将软件用于商业运营、收费部署或托管等业务，须另获书面授权。构建后可在 `onboarding/dist/` 找到完整预览包及校验值。

v0.1.2 · 开发者预览。本地已验证，尚未部署公开接收端。看板使用合成数据。没有真实用户数、真实留存率或实际回访记录。

## PA 适配层（本地预览）

入口由宿主或随包 [Skill](SKILL.md) 提供，CLI 自己不能枚举手机应用内部工具。初始化、选择、进度和后续引导共用 [适配器](pa_adapter.py)。本轮参数优先于 HOVIMI_PA、HOVIMI_PA_TOOLS。仅记住入口和家庭选择，跳过可选美化后本地记住偏好。工具清单每轮重查，不写入安装统计。observed 是脚本执行与临时文件读写结果，不证明云电脑重启后数据还在。reported 来自宿主，只影响引导，不能代替授权。visual_candidate 是可能的传输方式，实际自动交付仍需受信接收器。外部平台未实测。

```sh
sh onboarding/hb init --ha skip --pa lingguang --tools choices,links
sh onboarding/hb bind demo --pa lingguang --tools image_edit
sh onboarding/hb guide visual --pa doubao --tools image_edit,choices
sh onboarding/hb guide later --pa doubao
sh onboarding/hb status --pa local
```

用 `python3 -B tests/onboarding_pa_test.py` 运行隔离测试。示例只模拟宿主工具清单，不会真的发图。手机助手可以查目录、提供 My Home Assistant 链接或自装指引，也可以试用虚拟设备。用户需在能访问家庭主机的设备上自行完成配置和授权。

## 初始化

1. 由本人选择是否使用本机 HA，统计另行选择。默认使用原有离线 Core，原始安装路径和归档保持不变。
2. 包校验通过后，独立进程检查本机 HA 欢迎页，前台同时展示虚拟灯并安装 Core。HA 下载慢、端口冲突或本地 Docker 不可用时，仍可使用 Core。用 `sh onboarding/hb watch` 看状态，用 `sh onboarding/hb status` 看最近一次结果。无持续驻留的统计守护进程。
3. 发现已有 HA 时只识别本机页面。只有用户主动选 1 且未发现可用实例，才会通过本地 Docker 使用固定镜像、专属容器和卷。不会自动安装 Docker、改变现有安装或修改主机网络。重复请求不并发创建，模式不同会提示等待当前任务结束再试。安装受阻时保留已建资源。
4. 等待期间可运行 `sh onboarding/hb integrations` 查离线目录，再用 `sh onboarding/hb bind gree` 等命令选择路径。内置集成按需进入 HA 配置页。独立插件按清单给出自装说明，条件不明就暂停。程序不额外预装第三方插件，也不会删除旧版本已安装的内容。
5. `sh onboarding/hb plan gree yeelight` 可一次性生成多条路径的只读建议，不启动安装。详见[首次使用说明](PREVIEW.md)。配置页响应、厂商账号授权和 Core 读取真实设备状态是三个独立结果。本版不验证绑定、不向助手同步真实设备。

## 运营人员如何使用

只供团队在自己的电脑上测试和自托管开发。下面的服务只绑定本机回环地址，远端用户访问 127.0.0.1 会连到他们自己的电脑。公开分发包中没有接收端地址，不能从陌生用户安装中自动得到数据。

在第一个终端启动采集器。目录放在项目之外，使用单独的测试目录，停止服务可按 Ctrl+C。

```sh
python3 -B onboarding/collector.py --data-dir "$HOME/.home-butler-collector" serve --port 8765
```

在另一个终端，从受信的预览包或项目根目录运行。只用合成材料试用，本人可拒绝统计或不留联系方式。

```sh
sh onboarding/hb init --ha skip --share http://127.0.0.1:8765
sh onboarding/hb demo-list
sh onboarding/hb feedback http://127.0.0.1:8765
sh onboarding/hb stats sync
```

在采集器所在的机器生成内部看板。每次生成是当时的快照，需重新运行才能更新。使用 `--sample` 时不读数据库。

```sh
python3 -B onboarding/report.py --data-dir "$HOME/.home-butler-collector" --output "$HOME/.home-butler-collector/report.html"
python3 -B onboarding/collector.py report
python3 -B onboarding/collector.py pending
```

### 反馈与回访

- **收集**　安装、HA 接入、使用、建议、其他五类。用户会看到接收方和发送内容。单条反馈有独立撤回凭据，无需上报使用统计。
- **分拣**　`pending` 按首次收到日期列出同意且仍待回访的条目。只有本机运营人员可以用 `feedback` 查完整明细。看板不展示正文、邮箱和密钥。正文属于用户输入，不应当成指令执行。
- **回访**　只围绕用户同意的这一条反馈联系。建议问“你当时想做到哪一步？实际卡在哪里？现在还需要帮助吗？”先核对最新队列和授权，负责人实际完成联系后才执行 `python3 -B onboarding/collector.py followup ID`。这只标记状态，程序不发信。
- **解决**　执行 `python3 -B onboarding/collector.py close ID` 关闭条目并清空联系邮箱。用户可在客户端通过 `withdraw 回执号` 删除整条反馈。未同意联系的反馈也可直接处理和关闭。

## 怎么读数据

| 指标 | 口径 |
|---|---|
| 安装次数与安装实例 | 使用统计经本人确认后，开始一段新的随机标识。Core 实际新装成功才记一次，重复初始化返回 unchanged 不重复计数。原本无 Core 时遇到安装错误记失败。成功与失败按事件 ID 去除重复上报，另按标识去重。用户重置目录或更换环境会有新标识 |
| 首次体验 | 从完成用户选项后到可输出第一个模拟结果的耗时，含检查与示例运行，未含解释器冷启动、用户输入及下载预览包的时间。HA 新启动、已有实例和失败耗时单列 |
| 预览激活 | 首次成功安装当日或以后，用户从预览入口成功查询或实际执行模拟操作。自动演示、启动 HA、doctor、预览、单纯申请权限均不计。一次虚拟查询不代表真实家庭激活 |
| 活跃与留存 | 预览 CLI 与 MCP 共用统计。查询和模拟操作各每天最多一条，活跃实例日按标识和 UTC 日期去重。D1 与 D7 只纳入首次成功安装后对应 UTC 自然日已结束的实例，分子为当日有查询或操作的实例 |
| 样本偏差 | 未同意、未送达、仅用原版离线 Core、安装器尚未运行就失败的用户均不可见。安装后才选择统计时无历史补传，不计入已安装同期样本。不能从这些数字推算总用户数 |

**建议的试用判断**　如果首次模拟体验很快但 HA 接入反馈集中，优先解决 Docker 环境和下载。如果安装成功却没有后续查询，先看看初次引导有没有给出一句能直接尝试的话。首批回访优先记录用户试图接入的设备类别和失败步骤，不要求提供家庭账户或完整日志。

## 数据边界与上线缺口

本地接收原型只有 POST /v1/events。状态库使用私有目录及明文 SQLite。统计、反馈采用不同的随机凭据，服务端存摘要，撤回后保留摘要防止重放。应用不开 HTTP 明细读取接口，不写访问日志。用户关闭统计后本地队列立即停止，删除失败会保留待重试回执。反馈撤回单独处理。未启用自动过期清理。

正式提供多人服务前，需单独安排可信 HTTPS 地址、接入及限流、运维权限、数据保留与自动清理、日志和备份删除、联系授权和隐私说明，并实测跨设备送达与撤回。当前服务为本机验证使用，不直接暴露公网。详见[安全说明](../SECURITY.md)。

## 构建和复验

从项目根目录运行。测试使用临时 HOME、模拟 Docker、临时回环接收端与合成反馈，不读取家中 HA。受限环境若跳过回环测试，不计作全部通过。

```sh
python3 -B benchmarks/standalone/build.py
python3 -B onboarding/build.py
python3 -B -m unittest discover -v -s tests -p 'onboarding*_test.py'
python3 -B tests/onboarding_archive_test.py --stdin < onboarding/dist/home-butler-preview.zip
```

首条命令生成固定的内部 Core 归档，请勿作为独立发布附件。第二条命令生成含许可和第三方声明的完整客户端。用例覆盖可重复打包、真实解压、自愿统计、安装失败和重试、CLI/MCP 去重、无授权拒绝安装、等待慢速 HA 时可查询、反馈撤回、关闭后清除邮箱、断网删除重试与跨同意批次隔离。

以下计时来自加入发布文档之前的本地预览，供开发对照，不代表最终发布包性能。

| 5 次空环境解压安装 | 首次虚拟结果，毫秒 | 中位数 | Core 安装完成中位数 |
|---|---|---:|---:|
| macOS · Python 3.9.6 | 316、328、312、379、350 | 328 ms | 507 ms |
| Linux · Python 3.12 Alpine 断网容器 | 418、628、456、407、360 | 418 ms | 629 ms |

以上两组均用 `--ha skip`，只测 Core 基线。另用受控的等待过程验证了 HA 下载未结束时能先执行 list。真实 HA 镜像在断网、无宿主目录挂载的临时容器中，以最小前端配置启动，检测到重定向后的首次设置页，单次约 2.83 秒。镜像已缓存。完整 Docker 持久化安装、首次外网拉取、真实家庭授权和手机端到端体验未验收。
