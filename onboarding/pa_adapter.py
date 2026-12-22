"""Small, offline PA adapter. A capability is never a permission."""
from dataclasses import dataclass
import os
import tempfile

PROVIDERS = {"lingguang": "灵光", "doubao": "豆包", "other": "其他助手", "local": "本机"}
TOOLS = frozenset({"choices", "links", "image_edit", "attachment", "bytes", "draft_upload"})


@dataclass(frozen=True)
class Features:
    native_edit: bool = False
    result: str = "unknown"
    can_deliver: bool = False


def route(provider, features):
    if provider not in PROVIDERS:
        raise ValueError("未知助手")
    if not features.native_edit:
        return "local_preview"
    if features.can_deliver and features.result in {"attachment", "bytes"}:
        return features.result
    return "choose_file"


def host_inventory(probe):
    """Ask the host's non-mutating inventory, never invoke a billable tool to test it."""
    available = set()
    for tool in sorted(TOOLS):
        try:
            if probe(tool) is True:
                available.add(tool)
        except (OSError, LookupError, NotImplementedError):
            continue
    return available


def features(tools):
    # A handle is preferable to passing the full image through a conversation.
    result = next((k for k in ("attachment", "bytes") if k in tools), "unknown")
    return Features("image_edit" in tools, result, "draft_upload" in tools)


def file_probe(directory):
    """Test a private scratch file, without reading user files or claiming persistence."""
    try:
        with tempfile.TemporaryFile(dir=directory) as f:
            f.write(b"hb")
            f.seek(0)
            return f.read() == b"hb"
    except OSError:
        return False


def inventory(value):
    if value is None:
        value = os.environ.get("HOVIMI_PA_TOOLS", "")
    names = {name.strip() for name in value.split(",")}
    return host_inventory(names.__contains__)


def guidance(data, provider, reported, local_io, topic="setup"):
    """Normalize one next step for a host. All side effects stay with the owner."""
    mobile = provider != "local"
    pairing = data["pairing"]
    if mobile:
        data.pop("local_url", None)
    usable = reported if local_io else reported - {"draft_upload", "bytes", "attachment"}
    visual = route(provider, features(usable))
    # No live draft receiver ships in this client. Declarations cannot enable it.
    data["pa"] = dict(provider=provider, observed=dict(shell=True, scratch_io=local_io),
                      reported=sorted(reported), visual_candidate=visual,
                      visual="choose_file" if visual != "local_preview" else visual,
                      automatic_upload=False)
    step = {}
    if topic == "later":
        action, message = "pause", "好的，想继续时告诉我就行。"
    elif not data["core_installed"]:
        action, message = "install", "要先安装 Hovimi 吗？"
    elif topic == "visual":
        if visual == "local_preview":
            action, message = "keep_original", "可以先保留原户型图，不影响体验虚拟家庭。"
        else:
            action = "ask_image_consent"
            message = ("想让" + PROVIDERS[provider] + "美化一张户型示意图吗？"
                       "需要把图片交给助手处理。你也可以跳过。")
            step["choices"] = {"continue": "用示意图试试", "skip": "先跳过"}
            step["requires_owner"] = True
    elif topic == "image_ready":
        action, message = "keep_result", "请保留刚生成的图片。当前预览还不能自动导入，原户型不会改变。"
    elif topic == "image_failed":
        action, message = "check_result", "先看看对话里有没有生成结果，避免重复生成或扣费。可以继续使用原图。"
    else:
        action = pairing["action"]
        message = pairing.get("message", pairing.get("prompt"))
        for key in ("command", "choices"):
            if key in pairing:
                step[key] = pairing[key]
        if action == "read_demo":
            message = "先看看虚拟家庭里哪些灯亮着，还可以试着调暗书房灯。"
            if "image_edit" in reported and topic == "setup":
                step["after_success"] = "想试试用示意图预览家里的新风格吗？"
        elif action == "recover":
            message = data["note"] + "。可以先体验虚拟家庭，稍后再试。"
            step["choices"] = {"demo": "先试用", "later": "稍后再试"}
        elif action == "open_ha":
            step.update(url=pairing["action_url"], requires_owner=True,
                        label="打开 Home Assistant" if pairing["brand"] == "ha" else "打开 HA 配置")
        elif action == "manual":
            step.update(url=pairing["help"], requires_owner=True, label="阅读项目说明")
    presentation = "text"
    if "choices" in step and "choices" in reported:
        presentation = "choices"
    if "url" in step and "links" in reported:
        presentation = "link"
    data["guide"] = dict(action=action, message=message, presentation=presentation, **step)
    return data
