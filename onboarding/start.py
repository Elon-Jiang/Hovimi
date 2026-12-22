"""Home Butler preview launcher. The original offline skill stays untouched."""

import argparse
import contextlib
import json
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import client
import pair
import pa_adapter as pa

HERE = Path(__file__).resolve().parent
INSTALL = HERE.parent / "skills" / "home-butler" / "scripts" / "install.sh"
HB = Path.home() / ".home-butler" / "hb"
BUSY = {"component", "queued", "checking", "pulling", "starting", "waiting"}
LABELS = {
    "component": "旧版集成任务未结束，请确认旧进程状态。新版不会接手安装。",
    "component_failed": "旧版任务未成功。请检查原实例及配置卷，确认后再继续。",
    "skipped": "仅使用 Core 模拟体验",
    "queued": "HA 已排队，Core 可独立使用",
    "checking": "正在检查本机 HA",
    "pulling": "正在下载 HA 镜像，可以先体验虚拟家庭",
    "starting": "正在启动专属容器",
    "waiting": "等待 HA 页面响应",
    "ready": "HA 页面已响应，请本人完成首次设置。尚未授权 Core",
    "existing": "已发现本机 HA 页面，未改动实例，尚未授权 Core",
    "unavailable": "未找到本机 HA 或可用的本地 Docker。请检查环境再重试",
    "conflict": "端口或 Docker 资源冲突，未接管已有资源",
    "timeout": "HA 初始化超时，可用 ha existing 复查",
    "failed": "HA 初始化失败，检查 Docker 及网络后可重试",
}
HA_URL = "http://127.0.0.1:8123"


def show(**data):
    print(json.dumps(data, ensure_ascii=False), flush=True)


def elapsed(t):
    return int((time.monotonic() - t) * 1000)


def terminal():
    return sys.stdin.isatty() and sys.stderr.isatty()


def ask(question):
    if not terminal():
        raise ValueError("请由本人在交互终端确认")
    print(question, file=sys.stderr, end=" ", flush=True)
    answer = sys.stdin.readline()
    if not answer:
        raise ValueError("已取消")
    return answer.strip()


def spawn(*args):
    return subprocess.Popen(
        [sys.executable, "-I", "-B", str(Path(__file__).resolve()), *args],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        close_fds=True,
    )


def flush_later():
    with contextlib.suppress(OSError, ValueError):
        with client.edit() as s:
            if not s.get("share", {}).get("queue"):
                return
        spawn("_sync")


def generation(s):
    return s.get("share", {}).get("generation")


def finish_ha(s, stage, ms):
    job = s["ha"]
    job.update(stage=stage, ms=ms, checked_at=int(time.time()))
    if generation(s) == job.get("generation"):
        name = {"ready": "ha_ready", "existing": "ha_existing"}.get(stage, "ha_failed")
        client.record(s, name, ms)


def status_data(provider=None, tools=None, topic="setup"):
    with client.edit() as s:
        job = s.get("ha", {})
        stage = job.get("stage", "skipped")
        if stage in BUSY and time.time() - job["since"] > 600:
            stage = "timeout"
            finish_ha(s, stage, 600000)
        data = dict(
            core_installed=HB.is_file(),
            ha=stage,
            note=LABELS[stage],
            ha_mode=job.get("mode") if job.get("mode") in ("install", "existing") else "skip",
            selected=s.get("brand"),
            physical=False,
            sharing=bool(s.get("share")),
            unsent=len(s.get("share", {}).get("queue", [])),
            feedback_receipts=[
                k for k, r in s.get("receipts", {}).items() if not r.get("pending")
            ],
            pending_delete=[
                k for k, r in s.get("receipts", {}).items() if r.get("pending")
            ],
        )
        if "ms" in job:
            data["ha_ms"] = job["ms"]
            data["checked_at_unix"] = job.get("checked_at")
            data["note"] = "上次检查结果 · " + data["note"]
        if stage in ("ready", "existing"):
            data["local_url"] = HA_URL
        if "demo_ms" in s:
            data["demo_ms"] = s["demo_ms"]
        if provider and provider != "local":
            s["pa_provider"] = provider
        elif provider == "local":
            s.pop("pa_provider", None)
        provider = provider or s.get("pa_provider", "local")
        if topic == "later":
            s["visual_paused"] = True
        elif topic == "visual":
            s.pop("visual_paused", None)
        if topic == "setup" and s.get("visual_paused"):
            topic = "quiet"
    data["pairing"] = pair.guide(data.pop("selected"), stage, BUSY, mobile=provider != "local")
    return pa.guidance(data, provider, pa.inventory(tools), pa.file_probe(client.HOME), topic)


def ha_worker(ticket):
    import ha

    with client.edit() as s:
        job = s.get("ha", {})
        if job.get("ticket") != ticket or job.get("stage") != "queued":
            return 1
        job["stage"] = "checking"
        mode = job["mode"]
        started = job["start"]

    def update(stage):
        with client.edit() as s:
            current = s["ha"]
            if current["ticket"] != ticket or current["stage"] not in BUSY:
                raise ValueError("job_expired")
            current["stage"] = stage
            if stage not in BUSY:
                finish_ha(s, stage, elapsed(started))

    try:
        result = ha.prepare(mode, update)
    except Exception:
        result = "failed"
    update(result)
    flush_later()
    return 0


def start_ha(mode):
    if mode == "skip":
        return "skipped"
    ticket = secrets.token_hex(16)
    with client.edit() as s:
        prev = s.get("ha", {})
        if prev.get("stage") in BUSY and time.time() - prev["since"] <= 600:
            return (
                "already_running"
                if prev.get("mode") == mode
                else "busy_retry_after_completion"
            )
        s["ha"] = dict(
            stage="queued",
            ticket=ticket,
            mode=mode,
            since=time.time(),
            start=time.monotonic(),
            generation=generation(s),
        )
    try:
        spawn("_ha", ticket)
        return "started"
    except OSError:
        with client.edit() as s:
            if s["ha"]["ticket"] == ticket:
                finish_ha(s, "failed", 0)
        return "failed"


def choose_ha(mode):
    if mode is None and not terminal():
        return "skip"
    if mode in ("existing", "skip"):
        return mode
    print(
        "本机 127.0.0.1:8123 已有 HA 时仅检查页面。选择安装可能下载数 GB 镜像，"
        "创建并启动持久 Docker 容器 home-butler-ha 和专属配置卷。"
        "HA 可独立联网和发现设备，需本人开户。",
        file=sys.stderr,
    )
    print("只准备通用 HA。不会额外下载品牌插件，也不会移除已有配置。", file=sys.stderr)
    reply = ask("1 复用或安装 HA　2 仅检查已有 HA　回车 跳过")
    if reply not in ("", "1", "2"):
        raise ValueError("已取消 HA 选择")
    return {"1": "install", "2": "existing", "": "skip"}[reply]


def opt_in(url):
    url = client.origin(url)
    print(
        "接收方 "
        + url
        + "。可选分享随机安装标识、UTC 日期、安装和演示及 HA 结果与耗时、"
        "查询/模拟执行/打开反馈的活跃日。联网会让接收方看到 IP。"
        "不上传设备、命令、户型、凭据或邮箱。stats off 可停止并请求删除。",
        file=sys.stderr,
    )
    if ask("同意请键入 YES，否则回车跳过") == "YES":
        client.enable(url)


def installer(*args):
    result = subprocess.run(
        ["sh", str(INSTALL), *args],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=30,
    )
    try:
        item = json.loads(result.stdout)
    except ValueError:
        item = {}
    if result.returncode or not item.get("ok"):
        raise ValueError(item.get("error", "Core 安装或校验失败"))
    return item


def init(mode, url, provider=None, tools=None, brand=None):
    if brand is not None:
        brand = pair.resolve(brand)
    if provider and provider != "local":
        if mode not in (None, "skip"):
            raise ValueError("请由本人在家庭主机准备 HA")
        mode = "skip"
    if url:
        opt_in(url)
    interactive = mode is None and terminal()
    mode = choose_ha(mode)
    started = time.monotonic()
    with client.edit() as s:
        consent = generation(s)
    installing = not HB.exists()
    try:
        installer("check")
        requested = start_ha(mode)
        # Demo reads the verified bundle only. Core writes to a separate, locked home.
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=1) as worker:
            core_job = worker.submit(installer)
            try:
                demo = installer("demo")
                lights = demo["lights_on"]
            except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
                show(event="demo", ok=False, physical=False, note="虚拟示例不可用，继续检查 Core 安装结果。")
            else:
                ms = elapsed(started)
                show(event="demo", source="simulation", physical=False, lights_on=lights,
                     demo_ms=ms, note="仅为独立示例，未读取家庭设备")
                with client.edit() as s:
                    if "demo_ms" not in s:
                        s["demo_ms"] = ms
                        if consent == generation(s):
                            client.record(s, "first_demo", ms)
            info = core_job.result()
    except (ValueError, OSError, subprocess.TimeoutExpired):
        if installing:
            with client.edit() as s:
                if consent == generation(s):
                    client.record(s, "install_fail", elapsed(started))
        flush_later()
        raise
    with client.edit() as s:
        if info["status"] == "installed" and consent == generation(s):
            client.record(s, "install_ok", elapsed(started))
        if brand:
            s["brand"] = brand
    state = status_data("local" if interactive else provider, tools)
    show(
        event="core",
        status=info["status"],
        core_ms=elapsed(started),
        ha_request=requested,
        next=state["guide"]["message"],
        **state,
    )
    flush_later()
    if interactive and not brand:
        selection = ask("输入品牌或设备关键词，输入 ha 打开已有 HA 的指引，回车先试虚拟家庭")
        if not selection or selection.lower() in pair.MENU:
            return bind(selection.lower() or "demo", False, "local", tools)
        try:
            selected = pair.resolve(selection)
            options = pair.matches(selected)
        except ValueError:
            options = pair.search(selection)
        if not options:
            show(event="pairing", bound=False, message="暂无匹配项，可用 sh onboarding/hb integrations 查看目录。")
            return 0
        if len(options) > 1 or selection.casefold() != options[0]["id"]:
            for number, entry in enumerate(options, start=1):
                print(f'{number} {entry["brand"]} · {entry["route"]}  {entry["message"]}', file=sys.stderr)
            choice = ask("选编号，回车稍后决定")
            if not choice:
                return 0
            if choice not in {str(i + 1) for i in range(len(options))}:
                raise ValueError("无效编号，未更改选择")
            target = options[int(choice) - 1]
        else:
            target = options[0]
        return bind(target["id"], False, "local", tools)
    return 0


def bind(brand, launch, provider=None, tools=None):
    selected = pair.resolve(brand)
    if launch:
        if not terminal() or provider not in (None, "local"):
            raise ValueError("请本人在家庭主机的终端打开配置")
        preview = pair.guide(selected, "ready", BUSY)
        if preview.get("integration", {}).get("policy") != "ha_config":
            raise ValueError("仅能打开本人明确选择的内置配置页")
    with client.edit() as s:
        if launch and (provider or s.get("pa_provider", "local")) != "local":
            raise ValueError("请本人在家庭主机用 --pa local 继续")
        s["brand"] = selected
    data = status_data(provider, tools)
    pairing = data["pairing"]
    if launch:
        if (data["pa"]["provider"] != "local" or data["ha"] not in pair.READY
                or pairing["brand"] != selected or pairing["action"] != "open_ha"):
            raise ValueError("未打开页面。请确认本机 HA 已就绪、选择未变化，再运行 --open。")
        data["browser_opened"] = pair.launch(selected)
    show(event="pairing", **data)
    if terminal() and provider in (None, "local"):
        print(data["guide"]["message"], file=sys.stderr)
        if "url" in data["guide"]:
            print(data["guide"]["url"], file=sys.stderr)
        elif "command" in data["guide"]:
            print(data["guide"]["command"], file=sys.stderr)
    return 0


def feedback(url):
    with client.edit() as s:
        url = url or s.get("share", {}).get("url")
    if not url:
        raise ValueError(
            "请指定受信的反馈服务根地址，例如 hb feedback http://127.0.0.1:8765"
        )
    url = client.origin(url)
    if not terminal():
        raise ValueError("反馈须由本人在终端预览并提交")
    with client.edit() as s:
        client.record(s, "feedback_open")
    flush_later()
    category = ask(
        "选择主题 install 安装 / ha 接入 / usage 使用 / idea 建议 / other 其他"
    )
    message = ask("反馈内容（最多 500 字，勿填家庭数据、账号、密钥或联系方式）")
    contact = ""
    if ask("愿意由项目方就这条反馈邮件回访？键入 YES 或回车跳过") == "YES":
        contact = ask("回访邮箱")
        if not contact:
            raise ValueError("未填写回访邮箱，未提交")
    print(
        "将单独发送至 " + url,
        json.dumps(
            dict(
                category=category,
                message=message,
                contact=contact,
                followup=bool(contact),
            ),
            ensure_ascii=False,
        ),
        file=sys.stderr,
    )
    if ask("确认本次发送请键入 SEND，其他输入取消") != "SEND":
        show(sent=False, cancelled=True)
        return 0
    ref, ok = client.submit(url, category, message, contact)
    show(
        sent=ok,
        receipt=ref,
        withdraw="hb withdraw " + ref,
        note="已收到回执" if ok else "送达未确认，保留撤回凭据",
    )
    return 0 if ok else 1


def classify(raw, mcp):
    item = json.loads(raw)
    if mcp:
        response = item["result"]
        if response.get("isError"):
            return
        item = json.loads(response["content"][0]["text"])
    if not item.get("ok"):
        return
    r = item["result"]
    if "devices" in r or all(k in r for k in ("id", "source", "values")):
        return "query"
    if r.get("status") == "simulated":
        return "action"


def demo_only(line):
    """Filter locally, before the PA can see an owner-imported snapshot."""
    try:
        payload = json.loads(line)
        devices = payload["result"]["devices"]
        if payload["ok"] is not True or not isinstance(devices, list):
            raise ValueError()
        visible = [d for d in devices if d["source"] == "simulation" and d["id"].startswith("demo.")]
    except (AttributeError, ValueError, TypeError, KeyError):
        raise ValueError("无法读取虚拟家庭") from None
    return (json.dumps(dict(ok=True, physical=False, result=dict(devices=visible)),
                       ensure_ascii=False) + "\n").encode()


def core(args):
    if not HB.is_file():
        raise ValueError("请先运行 hb init")
    # Never launch arbitrary files left by an unrelated installation at this path.
    if HB.parent.is_symlink() or any(
        (HB.parent / name).is_symlink()
        or (HB.parent / name).read_bytes() != (INSTALL.parent / name).read_bytes()
        for name in ("hb", "manage.py", "manifest.json")
    ):
        raise ValueError("已安装的 Core 与预览包不一致，已停止调用")
    simulated = args == ["demo-list"]
    if simulated:
        args = ["list"]
    mcp = args == ["mcp"]
    # Pass through the real Core protocol. No event contains payloads or device identifiers.
    with subprocess.Popen(["sh", str(HB), *args], stdout=subprocess.PIPE) as child:
        for line in child.stdout:
            if simulated:
                line = demo_only(line)
            sys.stdout.buffer.write(line)
            sys.stdout.buffer.flush()
            with contextlib.suppress(
                KeyError, IndexError, AttributeError, ValueError, TypeError, OSError
            ):
                name = classify(line, mcp)
                if name:
                    with client.edit() as s:
                        changed = client.record(s, name)
                    if changed:
                        flush_later()
        return child.wait()


def main(args):
    os.umask(0o077)
    if args[:1] == ["_ha"] and len(args) == 2:
        return ha_worker(args[1])
    if args == ["_sync"]:
        return 0 if client.sync() else 1
    if args == ["demo-list"] or args and args[0] in (
        "list",
        "read",
        "doctor",
        "audit",
        "preview",
        "request",
        "policy",
        "owner",
        "mcp",
    ):
        return core(args)
    p = argparse.ArgumentParser(
        description="Home Butler 开发者预览，原有 Core 命令同样可用"
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init", help="安装 Core，在后台准备 HA")
    i.add_argument("--ha", choices=("install", "existing", "skip"))
    i.add_argument("--share", metavar="URL", help="在终端确认是否自愿参与使用统计")
    i.add_argument("--brand", help="用户已明确选择时免去重复询问")
    b = sub.add_parser("bind")
    b.add_argument("brand", help="路径 ID、品牌、ha 或 demo")
    sub.add_parser("integrations", help="离线检索集成清单").add_argument("query", nargs="?", default="")
    sub.add_parser("plan", help="只读比较多个接入路径").add_argument("routes", nargs="+")
    b.add_argument("--open", action="store_true")
    sub.add_parser("watch", help="查看后台 HA 准备进度，退出查看不会停止 HA")
    sub.add_parser("status", help="查看初始化进度与撤回凭据")
    h = sub.add_parser("ha")
    h.add_argument("mode", choices=("install", "existing"))
    h.add_argument("--pa", choices=pa.PROVIDERS)
    st = sub.add_parser("stats")
    st.add_argument("mode", choices=("on", "off", "sync"))
    st.add_argument("url", nargs="?")
    sub.add_parser("feedback").add_argument("url", nargs="?")
    sub.add_parser("withdraw").add_argument("receipt")
    sub.add_parser("uninstall", help="卸载 Core，保留数据和 HA，停止统计并请求删除")
    guide = sub.add_parser("guide", help="返回当前最合适的一步")
    guide.add_argument("topic", nargs="?", choices=("setup", "visual", "image_ready", "image_failed", "later"), default="setup")
    for name in ("init", "bind", "status", "watch", "guide"):
        parser = sub.choices[name]
        parser.add_argument("--pa", choices=pa.PROVIDERS, help="由助手提供入口标识")
        parser.add_argument("--tools", help="助手在本轮可用的工具，逗号分隔")
    a = p.parse_args(args)
    if a.cmd == "integrations":
        show(**pair.directory(a.query))
        return 0
    if a.cmd == "plan":
        show(**pair.plan(a.routes))
        return 0
    provider = getattr(a, "pa", None) or os.environ.get("HOVIMI_PA")
    if not provider and a.cmd in ("init", "ha"):
        with client.edit() as s:
            provider = s.get("pa_provider")
    if provider and provider not in pa.PROVIDERS:
        provider = "other"
    tools = getattr(a, "tools", None)
    if a.cmd == "ha" and provider and provider != "local":
        raise ValueError("请本人在家庭主机检查或准备 HA")
    if a.cmd == "guide":
        state = status_data(provider, tools, a.topic)
        show(pa=state["pa"], guide=state["guide"], physical=False)
        return 0
    if a.cmd == "bind":
        return bind(a.brand, a.open, provider, tools)
    if a.cmd == "init":
        return init(a.ha, a.share, provider, tools, a.brand)
    if a.cmd == "feedback":
        return feedback(a.url)
    if a.cmd == "watch":
        prev = None
        try:
            while True:
                data = status_data(provider, tools)
                if data["ha"] != prev:
                    show(**data)
                    prev = data["ha"]
                if prev not in BUSY:
                    flush_later()
                    return 0 if prev in ("ready", "existing", "skipped") else 1
                time.sleep(0.5)
        except KeyboardInterrupt:
            return 130
    if a.cmd in ("status", "ha"):
        change = {"ha_request": start_ha(choose_ha(a.mode))} if a.cmd == "ha" else {}
        show(**change, **status_data(provider, tools))
        flush_later()
    elif a.cmd == "stats" and a.mode == "on":
        if not a.url:
            raise ValueError("请提供受信的统计服务根地址")
        opt_in(a.url)
        show(sharing=status_data()["sharing"])
    elif a.cmd == "stats" and a.mode == "sync":
        ok = client.sync()
        show(synced=ok, unsent=status_data()["unsent"])
        return 0 if ok else 1
    else:
        if a.cmd == "withdraw":
            pending = [a.receipt] if client.withdraw(a.receipt) else []
        else:
            pending = client.stop()
        if a.cmd == "uninstall":
            show(**installer("uninstall"), ha_retained=True)
        show(deletion_pending=pending, retry=["hb withdraw " + ref for ref in pending])
        return 1 if pending else 0
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError, subprocess.TimeoutExpired, KeyError, TypeError) as exc:
        show(
            ok=False, error=str(exc) if type(exc) is ValueError else type(exc).__name__
        )
        sys.exit(2)
