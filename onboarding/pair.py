"""Personal, local setup. Leave account, consent and callback handling to HA."""
import hashlib
import io
import json
import re
import tempfile
import time
import urllib.request
import webbrowser
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit, parse_qs

LOCAL = "http://127.0.0.1:8123"
FLOW = LOCAL + "/config/integrations/dashboard/add?domain=xiaomi_home"
MY = "https://my.home-assistant.io/redirect/config_flow_start/?domain=xiaomi_home"
DOC = "https://github.com/XiaoMi/ha_xiaomi_home"
ARCHIVE = DOC + "/releases/download/v0.5.0/xiaomi_home.zip"
SHA = "fa093245846a1118c4b1d751dbe1e6298ceeccc66734ac830c062091e09496e3"
MENU = {"xiaomi": "米家（小米）", "ha": "已有 Home Assistant", "demo": "先体验虚拟家庭"}


def guide(brand, stage, busy):
    data = dict(brand=brand, bound=False)
    if not brand:
        return dict(**data, prompt="你家用哪个智能家居平台？", choices=MENU)
    if brand == "demo":
        return dict(**data, message="当前为虚拟家庭", command="sh onboarding/hb list")
    if stage in busy:
        return dict(**data, message="后台正在准备 HA，可先体验虚拟设备",
                    command="sh onboarding/hb watch")
    if brand == "ha":
        return dict(**data, message="请本人在家庭主机打开 HA", action_url=LOCAL if stage in ("ready","existing") else "https://my.home-assistant.io/")
    if stage in ("ready", "existing"):
        return dict(**data, action_url=FLOW, command="sh onboarding/hb bind xiaomi --open",
                    message="在家庭主机继续米家授权，首次请本人设置 HA、确认风险及地区。", help=DOC)
    return dict(**data, action_url=MY, help=DOC,
                message="已有家庭 HA 和 Xiaomi Home 可在能访问它的浏览器继续。否则请在家庭主机运行 sh onboarding/hb init 并选择 1。")


def download():
    with urllib.request.urlopen(ARCHIVE, timeout=40) as resp:
        blob = resp.read(32 * 1024 * 1024 + 1)
    if hashlib.sha256(blob).hexdigest() != SHA:
        raise ValueError("小米集成校验失败，未安装")
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        if json.loads(z.read("manifest.json"))["domain"] != "xiaomi_home" or any(
            PurePosixPath(n).is_absolute() or ".." in PurePosixPath(n).parts
            for n in z.namelist()
        ):
            raise ValueError("小米集成结构不符合预期")
    return blob


def install(run, cid):
    # Only before the first start, on a newly created empty volume.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "custom_components"
        with zipfile.ZipFile(io.BytesIO(download())) as z:
            z.extractall(root / "xiaomi_home")
        run("container", "cp", str(root), cid + ":/config/", timeout=35)


def official(url):
    try:
        u = urlsplit(url)
        q = parse_qs(u.query)
        return (u.scheme == "https" and u.netloc == "account.xiaomi.com"
                and u.path == "/oauth2/authorize" and not u.fragment
                and q.get("response_type") == ["code"] and len(q.get("state", [])) == 1
                and len(q.get("client_id", [])) == 1 and len(q.get("redirect_uri", [])) == 1
                and bool(re.fullmatch(r"http://homeassistant\.local:8123/api/webhook/[A-Za-z0-9_-]+", q["redirect_uri"][0])))
    except (ValueError, TypeError, AttributeError):
        return False


def handoff(page):
    # Only follow an official link rendered by the local HA configuration dialog.
    if not page.url.startswith(LOCAL + "/config/integrations"):
        return False
    link = page.locator('a[href^="https://account.xiaomi.com/oauth2/authorize?"]:visible')
    if link.count() != 1 or not official(link.get_attribute("href", timeout=1500)):
        return False
    link.click(timeout=3000)
    return True


def launch():
    import ha
    if ha._probe() != "ha":
        raise ValueError("本机 HA 未响应，请先检查 HA")
    try:
        from playwright.sync_api import sync_playwright, Error
    except ImportError:
        return "native" if webbrowser.open(FLOW) else "manual"
    opened = False
    try:
        with sync_playwright() as pw:
            opts = dict(headless=False, args=[
                "--host-resolver-rules=MAP homeassistant.local 127.0.0.1"
            ])
            try:
                browser = pw.chromium.launch(**opts)
            except Error:
                browser = pw.chromium.launch(channel="chrome", **opts)
            page = browser.new_page()
            page.goto(FLOW, wait_until="commit")
            opened = True
            deadline = time.monotonic() + 600
            clicked = False
            resumed = False
            while not page.is_closed() and browser.is_connected():
                if not clicked and time.monotonic() < deadline:
                    if page.url.startswith((LOCAL + "/lovelace", LOCAL + "/home")) and not resumed:
                        resumed = True
                        page.goto(FLOW, wait_until="commit")
                    clicked = handoff(page)
                page.wait_for_timeout(600)
            return "closed"
    except Error:
        if opened:
            return "closed"
        return "native" if webbrowser.open(FLOW) else "manual"
