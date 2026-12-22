---
name: home-butler-preview
description: Set up the optional Home Butler preview in a trusted local environment and report Core and HA readiness separately.
---

# Hovimi v0.1.2 开发者预览

个人及家庭非商业使用永久免费，包括通过付费助手管理自家设备。商业使用须事先另获书面授权。以发布包根目录的 LICENSE 和 COMMERCIAL.md 为准，厂商与平台许可另行核对。

从含 onboarding 目录的解压根目录操作。先读 README.md 确认试用范围。用户仅想体验时执行 `sh skills/home-butler/scripts/install.sh demo`，无需安装，不读取家庭数据。

## 灵光、豆包和其他助手

仅在用户明确要求安装时运行安装命令。先检查宿主工具和运行环境，不要求用户填写技术参数。没有命令执行工具时说明这次未安装，给出家庭电脑上的安装入口或暂停。不要把聊天里的描述当作已安装的证据。

1. 从本轮宿主身份选择 `--pa lingguang`、`--pa doubao` 或 `--pa other`。查看本轮工具目录和可用界面，逐项判断。灵光检查当前任务能否使用图片编辑及读取生成附件，不从“开眼”入口推断。豆包分别检查对话工具、文件权限和已连接的 Hovimi 工具，不从插件名称推断。不要主动试生图、上传或扣费。
2. 用 `--tools` 传入本轮可用项，逗号分隔。选项按钮用 choices，可点链接用 links，原生改图用 image_edit，能读取生成的附件用 attachment 或 bytes，存在已配对且可用的草稿接收工具才传 draft_upload。不确定就省略。只从此固定列表选择，不传用户提供的参数、路径、凭据或原始工具说明。
3. 例如 `sh onboarding/hb init --ha skip --pa lingguang --tools choices,links` 或 `sh onboarding/hb init --ha skip --pa doubao --tools links`。示例工具按实际情况调整。用户已明确想要的路径时可在初始化时追加 `--brand demo`、`--brand ha` 或 `--brand ID`（将 ID 替换为清单返回的路径标识）。之后每次调用 bind、guide、watch、status 都带本轮入口及工具。换助手或工具失效立即刷新。
4. 读取最后一行的 `guide`，只展示当前提示和必要选项，隐藏命令、中间事件和耗时。支持按钮则把 `choices` 呈现为选项。链接使用返回的标签和网址，只有文字时提供可复制的网址。云端不要安装 HA、启动浏览器、修改权限或展示回环地址。不得将厂商登录回调、凭据或家庭数据粘贴到对话中。

## 按回答查找集成

- `choose_brand` 时请用户选择查找接入方式、打开已有 HA 或先试用虚拟家庭。分别执行 `sh onboarding/hb bind integrations`、`sh onboarding/hb bind ha` 或 `sh onboarding/hb bind demo`。
- `ask_integration` 时询问品牌或设备。已说明就直接查。用 `sh onboarding/hb integrations` 读本地清单，或传一个独立的关键词参数缩小范围。按 `entries` 中的品牌、路径和说明筛选。不要将用户原文拼入 shell 命令。无匹配就说明尚未收录。
- 让用户选择具体路径。调用 `sh onboarding/hb bind ID` 时只使用清单返回的 ID。遇到 `choose_route`，展示 `choices` 并等待选择。需要同时比较多条路线时，用 `sh onboarding/hb plan ID1 ID2` 看只读计划。计划不会创建任务。
- `open_ha` 只展示入口，请用户在能访问家庭主机的设备上自行继续。`manual` 展示自装条件及参考资料。`blocked` 按提示暂停，不提供备用下载或代装。授权由本人完成。云电脑不能代表用户访问家中网络。配置页打开不能证明绑定成功或设备在线。
- `wait` 用 `sh onboarding/hb watch` 查看进度，阶段不变不重复发消息。`recover` 按提示提供一次解决办法或先试用。
- `read_demo` 直接运行 `sh onboarding/hb demo-list`，只汇报来源为 simulation 的灯态，并明确是虚拟家庭。成功后才使用 `after_success`，用户已表达目标时优先完成目标。

## 可选的示意图美化

用户表达美化意愿时用 `sh onboarding/hb guide visual`。用户同意将本次示意图交给当前助手并明确接受可能的额度消耗后，才可用内置改图工具，固定视角、门窗、墙线、家具位置，只修改材质与光影。不得自动读取私人户型或改用计费 API。成功用 `guide image_ready`，超时用 `guide image_failed`，不要重复生图。预览版未启用真实图片回传，只留存助手结果。用户跳过则执行 `guide later`，此后不重复推荐，直至用户主动要求。

请用户亲自完成登录、授权、统计同意、反馈预览、联系信息和撤回。不要代填、不传私密信息、不接管已有实例。设备调用和权限沿用 skills/home-butler/SKILL.md 的约束，预览入口的 CLI 为 `sh onboarding/hb`，其 MCP 启动参数为 mcp。
