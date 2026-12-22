"""Home Butler 0.1. No network connectors. One trusted OS account per instance."""

import datetime as dt, json, re, secrets, sys, time
from pathlib import Path
from __main__ import (
    ROOT as root,
    locked as lock,
    write,
    check,
    VERSION as version,
    owned,
)

STATE = root / "state.json"
MODES = ["ask", "auto", "notify", "window", "deny"]
RULES = {
    "light": {"power": bool, "brightness": (1, 100), "kelvin": (2700, 6500)},
    "switch": {"power": bool},
    "sensor": {"celsius": (-80, 100), "humidity": (0, 100)},
}


def guard(value, error="invalid_arguments"):
    if not value:
        raise ValueError(error)


def parse(raw):
    def unique(pairs):
        d = dict(pairs)
        guard(len(d) == len(pairs), "duplicate_field")
        return d

    try:
        return json.loads(raw, object_pairs_hook=unique)
    except (json.JSONDecodeError, UnicodeError, RecursionError):
        raise ValueError("invalid_json")


def keys(d, fields):
    guard(type(d) is dict and set(d) == set(fields.split()))


def validate(rule, value):
    if rule == bool:
        guard(type(value) is bool, "boolean_required")
    else:
        guard(type(value) is int and rule[0] <= value <= rule[1], "out_of_range")


def demo():
    return dict(
        schema=1,
        revision=0,
        policies={},
        pending={},
        audit=[],
        snapshots={},
        devices={
            "demo.bedroom": dict(
                room="主卧",
                kind="light",
                values=dict(power=False, brightness=40, kelvin=3500),
            ),
            "demo.study": dict(
                room="书房",
                kind="light",
                values=dict(power=True, brightness=70, kelvin=4000),
            ),
            "demo.plug": dict(room="客厅", kind="switch", values=dict(power=False)),
            "demo.sensor": dict(
                room="客厅", kind="sensor", values=dict(celsius=24, humidity=52)
            ),
        },
    )


def load():
    if not STATE.exists() and not STATE.is_symlink():
        return demo()
    check(STATE)
    data = parse(STATE.read_bytes())
    keys(data, "schema revision policies pending audit snapshots devices")
    guard(data["schema"] == 1, "unsupported_state")
    return data


def save(s):
    write(STATE, json.dumps(s, ensure_ascii=False, allow_nan=False).encode())


def snapshot(raw):
    guard(len(raw) <= 65536, "snapshot_too_large")
    data = parse(raw)
    keys(data, "schema observed_at devices")
    guard(data["schema"] == "hb.snapshot.v1")
    ts = data["observed_at"]
    guard(type(ts) is int and 0 < ts <= time.time(), "invalid_timestamp")
    items = data["devices"]
    guard(type(items) is list and 1 <= len(items) <= 64)
    result = {}
    for item in items:
        keys(item, "id room kind values")
        name = item["id"]
        guard(
            type(name) is str
            and re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", name)
            and "file." + name not in result,
            "invalid_device",
        )
        room = item["room"]
        guard(
            type(room) is str
            and re.fullmatch(r"[A-Za-z0-9一-鿿 _-]{1,32}", room)
            and room.strip()
        )
        kind = item["kind"]
        guard(type(kind) is str and kind in RULES)
        values = item["values"]
        guard(type(values) is dict and values and set(values) <= set(RULES[kind]))
        for key, v in values.items():
            validate(RULES[kind][key], v)
        result["file." + name] = dict(
            room=room, kind=kind, values=values, observed_at=ts
        )
    return result


def describe(s, device):
    guard(type(device) is str)
    real = device.startswith("file.")
    row = s["snapshots" if real else "devices"].get(device)
    guard(row is not None, "unknown_device")
    fields = {}
    for key in row["values"]:
        rule = RULES[row["kind"]][key]
        spec = (
            {"type": "boolean"}
            if rule == bool
            else {"type": "integer", "minimum": rule[0], "maximum": rule[1]}
        )
        can_write = not real and row["kind"] != "sensor"
        fields[key] = dict(schema=spec, writable=can_write)
        if can_write:
            fields[key]["policy"] = s["policies"].get(
                device + "/" + key, dict(mode="ask")
            )
    out = dict(
        id=device,
        **row,
        source="snapshot" if real else "simulation",
        capabilities=fields,
        live=False,
    )
    if real:
        out["freshness"] = (
            "unknown"
            if row["observed_at"] > time.time()
            else (
                "stale" if time.time() - row["observed_at"] > 300 else "recent_snapshot"
            )
        )
    return out


def verify(s, packet):
    keys(packet, "device field value revision")
    guard(
        type(packet["revision"]) is int and packet["revision"] == s["revision"],
        "stale_revision",
    )
    d = describe(s, packet["device"])
    k = packet["field"]
    guard(type(k) is str and k in d["capabilities"], "unknown_field")
    cap = d["capabilities"][k]
    guard(cap["writable"], "read_only")
    validate(RULES[d["kind"]][k], packet["value"])
    return cap["policy"]


def permitted(policy):
    mode = policy["mode"]
    if mode == "window":
        hour = dt.datetime.now(dt.timezone.utc).hour
        return policy["start"] <= hour < policy["end"]
    return mode in ("auto", "notify", "ask")


def apply(s, packet, approved=False):
    policy = verify(s, packet)
    guard(permitted(policy), "denied")
    guard(approved or policy["mode"] != "ask", "approval_required")
    device, field, value = packet["device"], packet["field"], packet["value"]
    s["devices"][device]["values"][field] = value
    s["revision"] += 1
    s["pending"].clear()
    row = describe(s, device)
    guard(row["values"][field] == value, "virtual_readback_failed")
    event = dict(
        device=device,
        field=field,
        value=value,
        revision=s["revision"],
        approved=approved,
        notice=policy["mode"] == "notify",
        at=int(time.time()),
        source="simulation",
    )
    s["audit"] = (s["audit"] + [event])[-100:]
    return dict(status="simulated", event=event, readback=row["values"][field])


def propose(s, kind, packet):
    now = int(time.time())
    s["pending"] = {k: v for k, v in s["pending"].items() if now < v["expires"]}
    guard(len(s["pending"]) < 16, "pending_limit")
    ref = secrets.token_hex(12)
    obj = dict(kind=kind, packet=packet, expires=now + 300)
    s["pending"][ref] = obj
    return dict(status="owner_required", id=ref, **obj)


def policy_change(s, a):
    mode = a.get("mode")
    guard(mode in MODES)
    keys(a, "device field revision mode" + (" start end" if mode == "window" else ""))
    if mode == "window":
        guard(
            type(a["start"]) is int
            and type(a["end"]) is int
            and 0 <= a["start"] < a["end"] <= 24
        )
    guard(
        type(a["revision"]) is int and a["revision"] == s["revision"], "stale_revision"
    )
    caps = describe(s, a["device"])["capabilities"]
    guard(
        type(a["field"]) is str and caps.get(a["field"], {}).get("writable"),
        "read_only",
    )
    return propose(s, "policy", a)


def dispatch(s, op, a):
    guard(type(a) is dict)
    if op == "doctor":
        keys(a, "")
        return dict(
            version=version,
            python=sys.version.split()[0],
            sources=["simulation", "snapshot"],
            ha_required=False,
            network=False,
            physical_control=False,
            third_party_oauth=False,
        )
    if op == "list":
        keys(a, "")
        return dict(devices=[describe(s, n) for n in (*s["devices"], *s["snapshots"])])
    if op == "read":
        keys(a, "device")
        return describe(s, a["device"])
    if op == "audit":
        keys(a, "")
        return dict(events=s["audit"])
    if op == "policy":
        return policy_change(s, a)
    if op in ("request", "preview"):
        p = verify(s, a)
        if op == "preview":
            return dict(status="preview_only", allowed=permitted(p), policy=p, packet=a)
        guard(permitted(p), "denied")
        return propose(s, "action", a) if p["mode"] == "ask" else apply(s, a)
    raise ValueError("unknown_tool")


def confirm(text):
    guard(sys.stdin.isatty() and sys.stderr.isatty(), "owner_terminal_required")
    print(
        "仅虚拟家庭或只读快照。确认以下内容后手动输入 YES\n"
        + json.dumps(text, ensure_ascii=False),
        file=sys.stderr,
        flush=True,
    )
    guard(sys.stdin.readline().strip() == "YES", "cancelled")


def owner(s, args):
    guard(len(args) == 2)
    guard(sys.stdin.isatty() and sys.stderr.isatty(), "owner_terminal_required")
    op, arg = args
    if op == "import":
        path = Path(arg)
        guard(
            not path.is_symlink() and path.is_file() and path.stat().st_size <= 65536,
            "invalid_snapshot",
        )
        with path.open("rb") as f:
            rows = snapshot(f.read(65537))
        confirm(dict(replace_snapshots_visible_to_local_agents=rows))
        s["snapshots"] = rows
    elif op == "clear":
        guard(arg == "snapshots")
        confirm(dict(remove_snapshots=len(s["snapshots"])))
        s["snapshots"] = {}
    else:
        guard(op in ("approve", "reject") and arg in s["pending"], "unknown_request")
        req = s["pending"][arg]
        guard(time.time() < req["expires"], "expired")
        confirm(dict(decision=op, request=req))
        guard(time.time() < req["expires"], "expired")
        del s["pending"][arg]
        if op == "reject":
            return dict(status="rejected")
        a = req["packet"]
        guard(a["revision"] == s["revision"], "stale_revision")
        if req["kind"] == "action":
            return apply(s, a, True)
        guard(req["kind"] == "policy")
        s["policies"][a["device"] + "/" + a["field"]] = {
            k: v for k, v in a.items() if k in ("mode", "start", "end")
        }
        s["audit"] = (
            s["audit"] + [dict(policy=a, at=int(time.time()), source="simulation")]
        )[-100:]
    s["pending"].clear()
    s["revision"] += 1
    return dict(status="updated")


def execute(op, a, owner_args=None):
    with lock():
        owned()
        check(root / "manifest.json")
        s = load()
        data = owner(s, owner_args) if owner_args is not None else dispatch(s, op, a)
        if owner_args is not None or op in ("request", "policy") or not STATE.exists():
            save(s)
        return dict(ok=True, physical=False, revision=s["revision"], result=data)


def tools():
    base = {
        "device": {"type": "string"},
        "field": {"type": "string"},
        "revision": {"type": "integer", "minimum": 0},
    }
    action = dict(base, value={"type": ["boolean", "integer"]})
    policies = dict(
        base, mode={"enum": MODES}, start={"type": "integer"}, end={"type": "integer"}
    )

    def tool(name, desc, props, required=None):
        return dict(
            name="hb_" + name,
            description=desc,
            inputSchema=dict(
                type="object",
                properties=props,
                required=list(props) if required is None else required,
                additionalProperties=False,
            ),
        )

    return [
        tool("doctor", "Check the local offline runtime", {}),
        tool("list", "List simulated devices and read-only snapshots. Never live.", {}),
        tool(
            "read",
            "Read by exact device id. Snapshots are historical.",
            {"device": base["device"]},
        ),
        tool(
            "preview", "Preview a virtual action without changing device state", action
        ),
        tool(
            "request",
            "Request one simulated action under the current policy. No physical control.",
            action,
        ),
        tool(
            "policy",
            "Propose a virtual device policy for owner review. Window requires UTC hours start and end.",
            policies,
            [*base, "mode"],
        ),
        tool("audit", "Show the last 100 virtual changes and notices", {}),
    ]


def error(e):
    return dict(
        ok=False,
        physical=False,
        error=str(e)
        if type(e) is ValueError and re.fullmatch("[a-z_]+", str(e))
        else "invalid_input_or_local_state",
    )


def rpc(msg):
    guard(
        isinstance(msg, dict)
        and msg.get("jsonrpc") == "2.0"
        and type(msg.get("method")) is str
    )
    method = msg["method"]
    p = msg.get("params", {})
    guard(isinstance(p, dict))
    if method == "initialize":
        v = p.get("protocolVersion")
        supported = ["2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"]
        return dict(
            protocolVersion=v if v in supported else supported[-1],
            capabilities={"tools": {}},
            serverInfo=dict(name="home-butler", version=version),
        )
    if method == "ping":
        return {}
    if method == "tools/list":
        return dict(tools=tools())
    guard(method == "tools/call", "method_not_found")
    name = p.get("name")
    guard(
        name in [t["name"] for t in tools()]
        and set(p) <= set(["name", "arguments", "_meta"])
    )
    try:
        r = execute(name[3:], p.get("arguments", {}))
    except (ValueError, OSError, KeyError, TypeError) as e:
        r = error(e)
    return dict(
        content=[dict(type="text", text=json.dumps(r, ensure_ascii=False))],
        isError=not r["ok"],
    )


def stdio():
    for line in sys.stdin.buffer:
        ident = None
        try:
            guard(len(line) <= 65536)
            msg = parse(line)
            guard(type(msg) is dict)
            if "id" not in msg:
                continue
            guard(type(msg["id"]) in (int, str))
            ident = msg["id"]
            response = dict(result=rpc(msg))
        except (ValueError, TypeError, KeyError) as e:
            response = dict(
                error=dict(
                    code=-32601 if str(e) == "method_not_found" else -32602,
                    message="invalid request",
                )
            )
        print(json.dumps(dict(jsonrpc="2.0", id=ident, **response)), flush=True)
    return 0


def main(args):
    try:
        if args == ["mcp"]:
            return stdio()
        if args and args[0] == "owner":
            r = execute("", {}, args[1:])
        else:
            guard(len(args) in (1, 2))
            r = execute(args[0], parse(args[1]) if len(args) == 2 else {})
    except (ValueError, TypeError, KeyError, OSError) as e:
        r = error(e)
    print(json.dumps(r, ensure_ascii=False, allow_nan=False))
    return 0 if r["ok"] else 2
