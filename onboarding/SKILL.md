---
name: home-butler-preview
description: Set up the optional Home Butler preview in a trusted local environment and report Core and HA readiness separately.
---

# Home Butler 开发者预览

个人及家庭非商业使用永久免费，包括通过付费助手管理自家设备。商业使用须事先另获书面授权。以发布包根目录的 LICENSE 和 COMMERCIAL.md 为准，厂商与平台许可另行核对。

从含 onboarding 目录的解压根目录操作。先读 README.md 确认试用范围。用户仅想体验时执行 `sh skills/home-butler/scripts/install.sh demo`，无需安装，不读取家庭数据。

用户明确要安装 Core 时可执行 `sh onboarding/hb init --ha skip`，输出 demo 后请立刻说明是虚拟示例。用户明确要求检测已有 HA 时使用 `sh onboarding/hb ha existing`。安装 HA 需要本人在终端运行 `sh onboarding/hb init` 后选择 1，不要模拟用户输入。等待期间先体验 `sh onboarding/hb list`。用 `sh onboarding/hb status` 看进度。页面可打开仅表示 HA 设置页可用，不能据此说已经连接家庭或设备在线。

请用户亲自完成登录、授权、统计同意、反馈预览、联系信息和撤回。不要代填、不传私密信息、不接管已有实例。设备调用和权限沿用 skills/home-butler/SKILL.md 的约束，预览入口的 CLI 为 `sh onboarding/hb`，其 MCP 启动参数为 mcp。
