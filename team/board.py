"""Render a script-free snapshot. No network, credentials or private messages."""

from html import escape


def render(state):
    daily = state["daily"]

    def table(headers, rows):
        head = "".join(f"<th>{h}</th>" for h in headers)
        data = "".join(
            "<tr>"
            + "".join(
                f"<td>{escape(str(v)) if v is not None else '—'}</td>" for v in row
            )
            + "</tr>"
            for row in rows
        )
        return (
            f"<table><thead><tr>{head}</tr></thead><tbody>{data}</tbody></table>"
            if data
            else "<p>暂无记录</p>"
        )

    def entries(items):
        return table(
            ["成员", "主题", "状态", "工作摘要", "协助人"],
            [
                (e["actor"], e["topic"], e["status"], e["text"], e.get("to"))
                for e in items
            ],
        )

    cards = "".join(
        f"<div>{title}<strong>{len(daily[field])}</strong></div>"
        for title, field in [
            ("今日记录", "entries"),
            ("旧任务审核通过", "verified"),
            ("待跟进 · 含往日", "follow_up"),
            ("今日缺报", "missing"),
        ]
    )
    jobs = table(
        ["任务", "负责人", "轮次", "待审核", "未决异议", "复核人"],
        [
            (
                k,
                v["owner"],
                v["epoch"],
                "是" if v["pending"] else "—",
                v["open_issues"],
                v["reviewer"],
            )
            for k, v in state["jobs"].items()
        ],
    )
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>AI Memory Hub · 工作看板</title>
<style>
body{{margin:4vw auto;padding:0 4vw;max-width:1050px;background:#f5f7fa;color:#172e43;font:16px/1.6 system-ui;overflow-wrap:anywhere}}
header,strong{{color:#006957}}header{{font-weight:700}}h1{{margin:.3em 0}}h2{{font-size:19px;margin:2em 0 .5em}}
section{{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:12px}}
div,table{{background:white;border-radius:12px}}div{{padding:16px}}strong{{display:block;font-size:32px}}
table{{width:100%;border-spacing:0;font-size:14px}}td,th{{text-align:left;padding:10px;border-bottom:1px solid #e2e8ec}}th{{color:#536679}}
@media(max-width:600px){{td,th{{padding:4px}}table{{font-size:12px}}}}
</style><header>AI MEMORY HUB　/　3.0　 ·　 {daily["day"]}</header>
<h1>团队工作看板</h1><p>阶段 {escape(state["phase"])}　在线心跳 {escape("、".join(state["online"]) or "无")}　未交日志 {escape("、".join(daily["missing"]) or "无")}</p>
<section><div>今日任务卡通过<strong>{daily["card_counts"]["accepted"]}</strong></div><div>今日退回<strong>{daily["card_counts"]["returned"]}</strong></div>{cards}</section><h2>待跟进</h2>{entries(daily["follow_up"])}
<h2>双向任务卡</h2>{table(["卡号","版本","执行人","审核人","进度","送达","阻塞原因","等待"],[(c["name"],c["version"],c["executor"],c["sender"],c["stage"],c["delivery"],{"uncertain":"结果不明，先核对产物","returned":"退回改版","takeover":"等待替补接管"}.get(c["stage"],""),c["waiting"]) for c in state.get("task_cards",[])])}
<h2>自动唤醒</h2>{table(["编号","发送","接收","状态","尝试次数"],[(w["id"],w["sender"],w["to"],w["state"],w["tries"]) for w in state.get("wakes",[])])}
<h2>交付与验收</h2>{table(["批次", "通过", "条目", "版本", "状态", "下一位", "重复次数"],
    [(name, str(batch["accepted"])+"/"+str(batch["total"]), item, row["version"], row["status"], row["next"], row["duplicates"])
     for name,batch in state.get("handoffs",{}).items() for item,row in batch["items"].items()])}
<h2>任务与复核</h2>{jobs}<h2>今日日志 · 成员自报</h2>{entries(daily["entries"])}
<p>本机快照 · reported 表示自报，审核结果以任务记录为准。</p></html>"""
