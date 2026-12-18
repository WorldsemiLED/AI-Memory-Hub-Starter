"""Durable direct requests. Called inside hub.call's SQLite write transaction."""

import hashlib
import secrets
from .hub import dump, require
from .handoff import identifier

ATTEMPTS = 3
LEASE = 90


def status(m, now):
    w = m["wake"]
    if m["ack"]:
        return "done"
    if now < w["until"]:
        return "running"
    if w.get("guard"):
        return "uncertain"
    if w.get("blocked") or w["tries"] >= ATTEMPTS:
        return "blocked"
    return "backoff" if w["after"] > now else "ready"


def enqueue(s, actor, to, name, text, msg, depth=0):
    require(actor != to and to in s["agents"] and identifier(name))
    require(type(text) is str and text.strip() and len(text.encode()) <= 8192)
    require(depth <= s.get("wake_depth", 4))
    if "workspace_id" not in s:
        s["workspace_id"] = secrets.token_hex(16)
    digest = hashlib.sha256(
        dump([s["workspace_id"], actor, to, name, text]).encode()
    ).hexdigest()
    for m in s["messages"]:
        if m["sender"] == actor and m.get("wake", {}).get("name") == name:
            require(m["wake"]["digest"] == digest)
            return m["id"]
    msg(to, text)
    m = s["messages"][-1]
    m["wake"] = dict(name=name, digest=digest, tries=0, until=0, after=0, depth=depth)
    return m["id"]


def process(s, a, p, now, msg):
    action = p["action"]
    if action == "send":
        require(
            identifier(p["name"]) and not p["name"].startswith(("reply.", "event."))
        )
        return enqueue(s, a, p["to"], p["name"], p["text"], msg)
    if action == "claim":
        times = [t for t in s.setdefault("starts", {}).get(a, []) if now - t < 60]
        if len(times) >= s.get("wake_limit", 6):
            return {"state": "limited"}
        for m in s["messages"]:
            if m["to"] != a or "wake" not in m or status(m, now) != "ready":
                continue
            w = m["wake"]
            token = secrets.token_hex(16)
            w.update(
                guard=p.get("idempotent") is not True,
                tries=w["tries"] + 1,
                until=now + LEASE,
                lease=hashlib.sha256(token.encode()).hexdigest(),
            )
            s["starts"][a] = times + [now]
            return dict(
                name=w["name"],
                id=m["id"],
                sender=m["sender"],
                text=m["body"],
                key=w["digest"],
                token=token,
                attempt=w["tries"],
                depth=w["depth"],
                remaining=s.get("wake_depth", 4) - w["depth"],
            )
        return {"state": "idle"}
    require(type(p["id"]) is int and p["id"] >= 0)
    m = s["messages"][p["id"]]
    w = m["wake"]
    if action == "reconcile":
        require(a == "chair" and status(m, now) in ("uncertain", "blocked"))
        require(p["key"] == w["digest"] and p["attempt"] == w["tries"])
        require(
            isinstance(p["evidence"], str) and 0 < len(p["evidence"].strip()) <= 256
        )
        decision = p["decision"]
        if decision == "not_run":
            require(w["tries"] < ATTEMPTS)
            w.update(guard=False, blocked=False, until=0, after=0)
        else:
            require(decision == "confirmed")
            m["ack"].append(m["to"])
        w.pop("lease", None)
        return True
    require(m["to"] == a and type(p["token"]) is str)
    require(
        status(m, now) == "running"
        and secrets.compare_digest(
            w["lease"], hashlib.sha256(p["token"].encode()).hexdigest()
        )
    )
    if action == "renew":
        w["until"] = now + LEASE
        return True
    if action == "fail":
        reason = p.get("reason", "unknown")
        require(reason in ("unknown", "permanent", "transient"))
        w.update(
            guard=reason == "unknown",
            blocked=reason == "permanent",
            until=0,
            after=now + 2 ** w["tries"] + secrets.randbelow(500) / 1000,
        )
    else:
        require(action == "finish")
        if "reply" in p:
            w["reply"] = enqueue(
                s,
                a,
                m["sender"],
                "reply." + str(m["id"]),
                p["reply"],
                msg,
                w["depth"] + 1,
            )
        m["ack"].append(a)
        w["until"] = 0
    del w["lease"]
    return True
