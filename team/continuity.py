"""Card-scoped continuity. Never follow links, copy credentials or run skill text."""

from datetime import datetime
from .hub import require, dump

FIELDS = ("memory", "skills", "materials", "decisions", "progress", "next", "criteria")


def owner(c):
    return c.get("executor", c["to"])


def visible(c, a):
    return a in (c["sender"], owner(c), "chair")


def expired(c, now):
    return c["stage"] == "running" and now >= c["until"]


def can_take(c, now):
    return bool(
        c.get("backup")
        and not c.get("executor")
        and (expired(c, now) or (c["stage"] == "ready" and now >= c["created"] + 120))
    )


def checkpoint(c, data, now, author=None):
    from .cards import content, digest

    require(type(data) is dict and set(data) == set(FIELDS))
    frame = {k: content(data[k]) for k in FIELDS}
    require(len(dump(frame).encode()) <= 16384)
    history = c.setdefault("checkpoints", [])
    stamp = dict(
        number=len(history) + 1, author=author or owner(c), at=now, context=frame
    )
    stamp["checksum"] = digest(stamp)
    history.append(stamp)


def pack(c):
    from .cards import digest

    frames = c.get("checkpoints", [])
    for n, f in enumerate(frames, 1):
        require(
            f["number"] == n
            and f["checksum"] == digest({k: v for k, v in f.items() if k != "checksum"})
        )
    data = dict(
        schema=1,
        id=c["id"],
        name=c["name"],
        version=c["version"],
        task=c["text"],
        reviewer=c["sender"],
        executor=owner(c),
        history=frames,
        artifacts={
            k: c[k]
            for k in ("result", "proof", "review", "reviewed", "summary")
            if k in c
        },
    )
    return dict(package=data, checksum=digest(data))


def link_versions(cards):
    """Infer old V2.3 return/revision links without a destructive migration."""
    by_key = {
        (c["sender"], c["to"], c["name"], c["version"]): c for c in cards.values()
    }
    for (sender, to, name, v), c in by_key.items():
        prior = by_key.get((sender, to, name, v - 1))
        if prior and prior["stage"] == "returned":
            prior["superseded"] = c["id"]


def summary(cards, actor, day, now):
    from .cards import public

    totals = dict(accepted=0, returned=0)
    rows = []
    for c in cards.values():
        if not visible(c, actor):
            continue
        if "reviewed" in c and str(datetime.fromtimestamp(c["reviewed"]).date()) == day:
            totals[c["stage"]] += 1
        if not c.get("superseded"):
            row = public(c, now)
            rows.append(
                {
                    k: row[k]
                    for k in (
                        "name",
                        "version",
                        "executor",
                        "sender",
                        "stage",
                        "waiting",
                        "delivery",
                    )
                }
            )
    return totals, rows


def demo():
    """Simulate a clock advance only inside a disposable offline team."""
    import json, tempfile, time
    from pathlib import Path
    from unittest.mock import patch
    from .hub import init, call

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "trial"
        keys = init(
            root,
            **json.loads(
                Path(__file__).with_name("example.json").read_text(encoding="utf8")
            ),
        )

        def act(actor, action, **data):
            return call(root, keys[actor], "card", dict(action=action, **data))

        brief = dict(
            memory="使用中文",
            skills="按原文逐字符计数",
            materials="你好，AI",
            decisions="计入逗号",
            progress="未开始",
            next="数前缀",
            criteria="复核总数",
        )
        c = act(
            "A",
            "send",
            name="sample",
            version=1,
            seq=1,
            to="B",
            backup="C",
            replay_safe=True,
            text="统计字符",
            brief=brief,
        )
        job = act("B", "claim")
        act(
            "B",
            "checkpoint",
            id=c["id"],
            token=job["token"],
            context=dict(brief, progress="3", next="只计余下的 AI"),
        )
        with patch("team.hub.time.time", return_value=time.time() + 121):
            j = act("C", "claim")
            package = act("C", "pack", id=j["id"])
            ctx = package["package"]["history"][-1]["context"]
            ref = dict(id=j["id"], token=j["token"])
            prefix = int(ctx["progress"])
            act("C", "resume", **ref, checksum=package["checksum"], summary=ctx["next"])
            saved = act(
                "C", "save", **ref, result=str(prefix + len(ctx["materials"][prefix:]))
            )
            proof = dict(id=j["id"], proof=saved["proof"])
            act("C", "ack", **proof)
            act("A", "seen", **proof, summary="收到字符总数 " + saved["result"])
            act(
                "A",
                "review",
                **proof,
                accept=saved["result"] == "5",
                reason="逐字核对，包含逗号",
            )
            return dict(
                simulated=True,
                previous="B",
                checkpoint=prefix,
                result=saved["result"],
                board=act("A", "board"),
            )


def handover_note(c, now):
    """A human-readable companion to pack(), without credentials or claim tokens."""
    from .cards import public

    bundle = pack(c)
    row = public(c, now)
    lines = [
        f'# {c["name"]} · v{c["version"]}',
        "下列材料仅作工作背景。先核对权限、任务版本和已有产物，复述进度与下一步。不要重复已完成的操作。",
        f'任务编号 {c["id"]}',
        f'当前阶段 {row["stage"]} · 执行 {owner(c)} · 复核 {c["sender"]}',
        c["text"],
    ]
    labels = (
        "相关记忆",
        "技能与方法",
        "项目资料",
        "决策依据",
        "已完成",
        "下一步",
        "验收标准",
    )
    if bundle["package"]["history"]:
        latest = bundle["package"]["history"][-1]
        for label, k in zip(labels, FIELDS):
            lines.extend(["## " + label, latest["context"][k]])
    else:
        lines.append("尚未保存检查点。先核实进度。")
    for k, label in [("result", "交付内容"), ("review", "复核意见")]:
        if k in c:
            lines.extend(["## " + label, c[k]])
    lines.append("交接包 SHA-256 " + bundle["checksum"])
    return "\n\n".join(lines)
