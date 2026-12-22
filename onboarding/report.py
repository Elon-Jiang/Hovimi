#!/usr/bin/env python3
"""Private, offline onboarding overview. Read only collector's aggregate stdout."""

import argparse
import json
import math
import subprocess
import sys
from datetime import datetime
from pathlib import Path

STYLE = """
*{box-sizing:border-box}
:root{--text:#182b44;--muted:#52657a;--line:#dbe3ec;--blue:#235bbd;--green:#08755d;--orange:#a24d12}
body{background:#fff;color:var(--text);font:14px/1.65 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif;margin:0;font-variant-numeric:tabular-nums}
main{width:min(970px,94%);margin:20px auto 36px}
header,footer,h2,.pair,.line{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
header{border-bottom:1px solid var(--line);padding:0 0 12px}
.brand{display:inline-flex;gap:9px;align-items:center;font-weight:700}
.brand svg{width:23px;height:23px}
small,footer{font-size:13px;color:var(--muted)}
h1{font-size:22px;line-height:1.4;letter-spacing:-.4px;margin:0}
h2{font-size:16px;line-height:1.4;margin:0 0 12px;border-left:3px solid var(--blue);padding-left:9px}
p{margin:7px 0;color:var(--muted)}
section{margin-top:20px}
.tag{font-size:13px;font-weight:600;background:#fff0d8;color:#8a460e;padding:2px 8px;border-radius:4px}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);margin:14px 0 9px;gap:1px;border:1px solid var(--line);background:var(--line);border-radius:9px;overflow:hidden}
.kpis div{background:white;padding:13px 17px}
.kpis span{font-weight:600}
.kpis b{display:block;font-size:27px;line-height:1.45;letter-spacing:-.5px}
.kpis small{display:block}
.kpis .primary{background:#f2f6ff}
.primary b{color:var(--blue)}
.loss{color:var(--orange)}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:0 32px}
.grid section{border-top:1px solid var(--line);padding-top:17px}
.line{margin:10px 0 4px}
.rail{height:7px;overflow:hidden;background:#edf1f6;border-radius:4px;margin:0 0 12px}
.rail i{display:block;height:100%;border-radius:4px}
.line b{font-size:15px}
.line span small{margin-left:6px}
.pair{padding:6px 0}
.pair+.pair{border-top:1px solid #ecf0f5}
code{display:block;white-space:normal;overflow-wrap:anywhere;line-height:1.75;color:#284868;font:13px/1.7 ui-monospace,SFMono-Regular,Menlo,monospace;background:#f3f6f9;padding:8px 11px;border-radius:5px;margin-top:8px}
footer{margin-top:18px;padding-top:12px;border-top:1px solid var(--line)}
@media(max-width:660px){main{width:92%;margin-top:12px}header,footer{gap:4px}.grid{grid-template-columns:1fr}.kpis{grid-template-columns:1fr 1fr}.kpis div{padding:9px 11px}.kpis b{font-size:23px}h1{font-size:20px}.line{gap:2px 6px}.line span small{margin-left:4px}}
@media print{main{width:100%;margin:0}body{font-size:12px;print-color-adjust:exact;-webkit-print-color-adjust:exact}section{break-inside:avoid}}
"""


def percentage(n, total):
    return f"{100 * n / total:.1f}%" if total else "—"


def meter(label, n, total, color="blue"):
    """Label and color come from local literals, never from collector input."""
    width = min(100, 100 * n / total) if total else 0
    return (
        f'<div class="line"><span>{label}<small>{n:,} / {total:,}</small></span>'
        f"<b>{percentage(n, total)}</b></div>"
        f'<div class="rail" aria-hidden="true"><i style="width:{width:.2f}%;'
        f'background:var(--{color})"></i></div>'
    )


def metric(name, value, caption, style=""):
    return (
        f'<div class="{style}"><span>{name}</span><b>{value}</b>'
        f"<small>{caption}</small></div>"
    )


def count(n):
    if type(n) is not int or n < 0:
        raise ValueError("Invalid count")
    return n


def main(argv=None):
    parser = argparse.ArgumentParser(description="为开发者预览生成离线汇总页，无需网络")
    parser.add_argument("--data-dir", type=Path, help="本机采集器目录")
    parser.add_argument("--output", type=Path, required=True, help="输出 HTML 文件")
    parser.add_argument(
        "--sample", action="store_true", help="仅生成合成示例，跳过采集器"
    )
    args = parser.parse_args(argv)
    if not args.sample and not args.data_dir:
        parser.error("请指定 --data-dir，或用 --sample 查看合成示例")
    if args.output.suffix.lower() not in {".html", ".htm"} or args.output.is_symlink():
        parser.error("请使用独立的 .html 输出路径")
    try:
        if args.sample:
            data = SAMPLE
        else:
            result = subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).with_name("collector.py")),
                    "--data-dir",
                    str(args.data_dir),
                    "report",
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                timeout=60,
                check=True,
            )
            data = json.loads(result.stdout)
        html = render(data, args.sample)
    except (
        OSError,
        subprocess.SubprocessError,
        KeyError,
        TypeError,
        ValueError,
        AttributeError,
    ):
        parser.exit(1, "无法读取采集器汇总。请核对目录、权限与采集器版本。\n")
    try:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(html, encoding="utf-8")
    except OSError:
        parser.exit(1, "无法保存报告，请核对本地输出路径与权限。\n")


SAMPLE = {
    "as_of_utc": "2026-12-22",
    "install_instances": 60,
    "successful_instances": 54,
    "install_attempts": 68,
    "activated_instances": 41,
    "active_instance_days": 119,
    "events": {
        "install_ok": 58,
        "install_fail": 10,
        "first_demo": 55,
        "ha_ready": 19,
        "ha_existing": 9,
        "ha_failed": 4,
        "query": 104,
        "action": 42,
        "feedback_open": 16,
    },
    "durations_ms": {
        "first_demo": {"n": 55, "median": 1720, "p95": 4860},
        "ha_existing": {"n": 9, "median": 270, "p95": 920},
        "ha_ready": {"n": 19, "median": 62200, "p95": 194200},
        "ha_failed": {"n": 4, "median": 12000, "p95": 100010},
    },
    "retention": {
        "D1": {"eligible": 50, "retained": 22},
        "D7": {"eligible": 32, "retained": 9},
    },
    "feedback_categories": {"install": 3, "ha": 4, "usage": 2, "idea": 2, "other": 1},
    "pending_followup": 3,
}


def duration(ms):
    if type(ms) not in (int, float) or not math.isfinite(ms) or ms < 0:
        raise ValueError("Invalid duration")
    return f"{ms:g} 毫秒" if ms < 1000 else f"{ms / 1000:,.2f} 秒"


def render(data, sample=False):
    # Interpolate only typed numeric fields and a canonical date. No raw strings,
    # IDs, directories, messages or contacts from collector reach the page.
    day = datetime.strptime(data["as_of_utc"], "%Y-%m-%d").date().isoformat()
    instances = count(data["install_instances"])
    success = count(data["successful_instances"])
    activated = count(data["activated_instances"])
    attempts = count(data["install_attempts"])
    failed = count(data["events"]["install_fail"])
    active_days = count(data["active_instance_days"])
    pending = count(data["pending_followup"])
    categories = [
        (title, count(data["feedback_categories"][key]))
        for key, title in (
            ("install", "安装问题"),
            ("ha", "Home Assistant"),
            ("usage", "使用问题"),
            ("idea", "建议"),
            ("other", "其他"),
        )
    ]
    total = sum(n for _, n in categories)
    status = "合成样例 · 无真实数据" if sample else "自愿上报 · 本地汇总"
    missing = "" if any(data["events"].values()) else "尚未采集到使用事件。"
    cards = (
        metric("尝试安装", f"{instances:,}", "按实例去重，含失败")
        + metric(
            "安装成功", f"{success:,}", f"占尝试实例 {percentage(success, instances)}"
        )
        + metric(
            "安装失败", f"{failed:,} 次", f"共 {attempts:,} 次尝试，含重试", "loss"
        )
        + metric(
            "查询或操作激活",
            f"{activated:,}",
            f"占成功实例 {percentage(activated, success)}",
            "primary",
        )
    )
    retention = ""
    for key, name in (("D1", "次日"), ("D7", "第 7 天")):
        row = data["retention"][key]
        eligible, retained = count(row["eligible"]), count(row["retained"])
        retention += meter(f"{key} · {name}再次使用", retained, eligible, "green")
        if not eligible:
            retention += "<small>暂无已满观察期的安装实例</small>"
    timings = ""
    for k, title in (
        ("first_demo", "首次体验"),
        ("ha_ready", "安装或启动 HA"),
        ("ha_existing", "发现已有 HA"),
        ("ha_failed", "HA 失败前等待"),
    ):
        row = data["durations_ms"][k]
        n = count(row["n"])
        times = f"{duration(row['median'])} / {duration(row['p95'])}" if n else "未采集"
        timings += f'<div class="pair"><span>{title} <small>× {n:,}</small></span><b>{times}</b></div>'
    feedback = (
        "".join(meter(title, n, total) for title, n in categories)
        if total
        else "<p>尚未采集到反馈。</p>"
    )
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Home Butler · 首次试用报告 · {status}</title><style>{STYLE}</style></head>
<body><main><header>
<span class="brand"><svg viewBox="0 0 32 32" aria-hidden="true"><path d="M3 13L16 3l13 10v15H3z" fill="#1b4fc7"/><path d="M10 24V13m0 6h7m0-6v11" fill="none" stroke="white" stroke-width="2.6"/><circle cx="23" cy="14" r="2.3" fill="#ffc052"/></svg>Home Butler ／ 开发者预览</span>
<small>{day} · UTC 汇总日</small></header>
<section><div class="line"><h1>首次试用与回访</h1><span class="tag">{status}</span></div>
<p><strong>{missing}</strong>仅纳入同意分享且已上报的记录。统计单位为安装实例，不代表独立用户或真实家庭激活。</p>
<div class="kpis">{cards}</div>
<small>累计成功安装 {count(data["events"]["install_ok"]):,} 次。同一实例可多次尝试，失败后重试成功也计入成功实例。分母为零时比例显示「—」。</small></section>
<div class="grid">
<section><h2>从安装到激活</h2>
{meter("成功实例 / 尝试实例", success, instances)}
{meter("激活实例 / 成功实例", activated, success)}
{meter("失败次数 / 尝试次数", failed, attempts, "orange")}
<p>首次安装成功当日及以后，出现查询或操作事件即计激活。演示和 HA 启动不计入。累计 <b>{active_days:,}</b> 个活跃实例日，同一实例同日去重。</p></section>
<section><h2>活跃留存</h2>{retention}
<p>首次成功安装日为 D0，按 UTC 自然日计算。分母仅含目标日已结束的成功实例，分子为当日发生查询或操作的实例。</p></section>
<section><h2>耗时分布 <small>中位数 / P95</small></h2>
{timings}
<p>「×」为事件数。首次演示和 HA 准备并行计时，已有 HA 单列。页面就绪仅代表能打开设置页。</p></section>
<section><h2>反馈分类 <small>共 {total:,} 条</small></h2>{feedback}</section>
</div>
<section><h2>待回访 <span>{pending:,} 条</span></h2>
<p>仅计同意回访且仍待处理的反馈。请在采集器所在机器的项目根目录执行以下命令，将 DIR 换成数据目录。明细只在本机查看。</p>
<code>python3 onboarding/collector.py --data-dir DIR pending</code>
</section>
<footer><span>内部使用 · 离线快照</span><span>{status}</span></footer></main></body></html>
"""


if __name__ == "__main__":
    main()
