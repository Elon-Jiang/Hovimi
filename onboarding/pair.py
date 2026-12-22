"""Read-only integration planner. Only an explicit owner action can open local HA."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import webbrowser

LOCAL = "http://127.0.0.1:8123"
MY = "https://my.home-assistant.io/"
CATALOG = Path(__file__).with_name("integrations.json")
# Review the projection from release/catalog.py before changing this pin.
PIN = "1b52b16d14274fea1b7b50fbae04ae18bb8854acea4bc0b196193633c247cb25"
MENU = {"integrations": "查找品牌或设备", "ha": "已有 Home Assistant", "demo": "先体验虚拟家庭"}
READY = {"ready", "existing"}
ERROR = "集成目录缺失或校验失败，请从可信来源重新获取预览包。仍可使用虚拟家庭。"


@lru_cache(maxsize=1)
def catalog():
    try:
        raw = CATALOG.read_bytes()
    except OSError:
        raise ValueError(ERROR) from None
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise ValueError(ERROR)
    return json.loads(raw)


def rows():
    return catalog()["entries"]


def search(query=""):
    term = query.strip().casefold()
    named = [r for r in rows() if term in (n.casefold() for n in (r["brand"], *r["aliases"]))]
    if named:
        return named
    return [
        r for r in rows()
        if any(term in s.casefold() for s in (
            r["id"], r["brand"], r["route"], r["message"], *r["aliases"], *r["keywords"]
        ))
    ]


def directory(query=""):
    entries = search(query)
    return dict(
        reviewed=catalog()["reviewed"], ha_version=catalog()["ha_version"],
        entries=entries, count=len(entries), brands=len({r["brand"] for r in entries}),
        automatic_install=False, bound=False, physical=False,
        message="请选择路径 ID，由本人完成配置。" if entries else "未收录，不能自动接入。",
    )


def matches(selection):
    term = selection.strip().casefold()
    # Exact IDs outrank display names. Never bind a fuzzy match.
    for r in rows():
        if term == r["id"]:
            return [r]
    return [r for r in rows() if term in
            (s.casefold() for s in (r["brand"], r["route"], *r["aliases"]))]


def resolve(selection):
    key = selection.strip().casefold()
    if key in MENU:
        return key
    found = matches(key)
    if not found:
        raise ValueError("未匹配到已审核路径。请用 sh onboarding/hb integrations 关键词 查询。")
    if len(found) > 1:
        return found[0]["brand"]
    return found[0]["id"]


def plan(selections):
    """Resolve each independent request without opening a browser or writing state."""
    entries = []
    seen = set()
    for name in selections:
        try:
            key = resolve(name)
        except ValueError as exc:
            entries.append(dict(action="blocked", message=str(exc), bound=False))
            continue
        if key not in seen:
            seen.add(key)
            entries.append(guide(key, "skipped", set(), mobile=True))
    return dict(steps=entries, physical=False, bound=False, automatic_install=False)


def config_url(domain, local):
    if not re.fullmatch("[a-z][a-z0-9_]+", domain) or not any(
        row["id"] == domain and row["policy"] == "ha_config" for row in rows()
    ):
        raise ValueError(ERROR)
    if local:
        return LOCAL + "/config/integrations/dashboard/add?domain=" + domain
    return MY + "redirect/config_flow_start/?domain=" + domain


def guide(brand, stage, busy, mobile=False):
    data = dict(brand=brand, bound=False, automatic_install=False)
    if not brand:
        return dict(**data, action="choose_brand", prompt="想接入什么设备？可以直接说品牌，也可以先试用。",
                    choices=MENU)
    if brand == "demo":
        return dict(**data, action="read_demo", message="当前为虚拟家庭", command="sh onboarding/hb demo-list")
    if brand == "integrations":
        return dict(**data, action="ask_integration", message="请说品牌或设备类型，我会先查接入方式。",
                    command="sh onboarding/hb integrations")

    if brand != "ha":
        try:
            found = matches(brand)
        except ValueError:
            return dict(**data, action="blocked", message=ERROR)
        if not found:
            return dict(action="blocked", brand=None, bound=False, automatic_install=False,
                        message="已保存的路径不再可用，请重新选择。")
        if len(found) > 1:
            return dict(**data, action="choose_route", message="有多条接入路径，请按设备或已有配置选择。",
                        choices={r["id"]: r["route"] + " · " + r["message"] for r in found})
        entry = found[0]
        data["integration"] = entry
        policy = entry["policy"]
        if policy == "manual":
            return dict(**data, action="manual", help=next(iter(entry["sources"].values())),
                        message=entry["message"] + " 仅提供资料，请本人核实来源和条款。不会代装或登录。")
        if policy != "ha_config":
            data["integration"] = {k: v for k, v in entry.items() if k != "sources"}
            return dict(**data, action="blocked", message=entry["message"] + " 当前不提供配置入口。")

    if stage in busy:
        return dict(**data, action="wait", command="sh onboarding/hb watch",
                    message="HA 正在后台准备。已保留选择，可先体验虚拟设备。")
    if stage not in READY and stage != "skipped":
        return dict(**data, action="recover", message="请在家庭主机检查 HA 后重试。")
    local = not mobile and stage in READY
    if brand == "ha":
        return dict(**data, action="open_ha", action_url=LOCAL if local else MY,
                    message="请在能访问家庭主机的设备上打开自己的 HA。")
    prompt = ("请在本机 HA 里确认配置。" if local else
              "如已有可访问的家庭 HA，请本人打开配置。否则先在家庭主机运行初始化。")
    domain = entry["id"]
    return dict(**data, action="open_ha", action_url=config_url(domain, local),
                message=entry["message"] + " " + prompt)


def launch(selection):
    """Do not take a URL from the caller, local state or a catalog source link."""
    import ha
    found = matches(selection)
    if len(found) != 1 or found[0]["policy"] != "ha_config":
        raise ValueError("此路径不开放自动跳转")
    if ha._probe() != "ha":
        raise ValueError("本机 HA 未响应，请先在家庭主机复查")
    return webbrowser.open(config_url(found[0]["id"], True))
