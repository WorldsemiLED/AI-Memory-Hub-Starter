"""Opt-in shared summaries. No transcript collection or remote writes."""

from datetime import date, datetime
import json
from .hub import dump, require


def process(db, state, actor, op, data, now, log):
    agents = state["agents"]
    today = datetime.fromtimestamp(now).date()
    db.execute("""CREATE TABLE IF NOT EXISTS journal(
        actor TEXT, ref TEXT, day TEXT, body TEXT, PRIMARY KEY(actor,ref))""")
    if op == "daily":
        day = date.fromisoformat(data.get("day") or str(today))
        entries = [
            dict(actor=a, **json.loads(b))
            for a, b in db.execute(
                "SELECT actor,body FROM journal WHERE day=? ORDER BY rowid", (str(day),)
            )
        ]
        latest = {}
        for who, when, body in db.execute(
            "SELECT actor,day,body FROM journal WHERE day<=? ORDER BY rowid",
            (str(day),),
        ):
            item = json.loads(body)
            latest[who, item["topic"]] = dict(actor=who, day=when, **item)
        missing = sorted(set(agents) - {e["actor"] for e in entries})
        from .continuity import summary

        totals, _ = summary(
            state.get("card_book", {}).get("cards", {}), actor, str(day), now
        )
        return dict(
            card_counts=totals,
            day=str(day),
            entries=entries,
            missing=missing,
            follow_up=[
                e for e in latest.values() if e["status"] in ("blocked", "help")
            ],
            verified=[
                dict(job=j, reviewer=e["reviewer"], author=e["author"])
                for j, v in state["jobs"].items()
                for e in v["versions"]
                if e.get("accepted") and e.get("verified_day") == str(day)
            ],
        )
    require(actor in agents)
    require(
        set(data)
        in ({"id", "topic", "status", "text"}, {"id", "topic", "status", "text", "to"})
    )
    require(
        all(isinstance(v, str) and v.strip() and len(v) <= 1000 for v in data.values())
    )
    require(data["status"] in ("reported", "active", "blocked", "help"))
    target = data.get("to")
    require(
        (target in agents and target != actor)
        if data["status"] == "help"
        else target is None
    )
    previous = db.execute(
        "SELECT body FROM journal WHERE actor=? AND ref=?", (actor, data["id"])
    ).fetchone()
    if previous:
        require(previous[0] == dump(data))
        return True
    db.execute(
        "INSERT INTO journal VALUES(?,?,?,?)",
        (actor, data["id"], str(today), dump(data)),
    )
    if target:
        messages = state["messages"]
        messages.append(
            dict(id=len(messages), sender=actor, to=target, body=data, ack=[])
        )
        db.execute("UPDATE state SET body=?", (dump(state),))
    log(op, data)
    return True
