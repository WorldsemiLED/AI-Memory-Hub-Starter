"""Pair-scoped cards. All transitions run under hub.call's write transaction."""

import hashlib
import secrets
import subprocess
import json
import tempfile
import time
import sqlite3
from pathlib import Path

from .hub import call, dump, require
from .handoff import identifier


def digest(value):
    return hashlib.sha256(dump(value).encode()).hexdigest()


def number(n):
    require(type(n) is int and 0 < n <= 2147483647)
    return n


def content(value):
    require(type(value) is str and value.strip() and len(value.encode()) <= 4096)
    return value


def public(card, now):
    row = {k: v for k, v in card.items() if k != "lease"}
    if row["stage"] == "running" and now >= row["until"]:
        row["stage"] = "uncertain"
    row["waiting"] = {
        "review": row["sender"],
        "accepted": "",
        "returned": row["sender"],
        "uncertain": "chair",
    }.get(row["stage"], row["to"])
    return row


def process(s, a, p, now, log):
    book = s.setdefault("card_book", {})
    cards = book.setdefault("cards", {})
    facts = book.setdefault("facts", {})
    action = p["action"]

    def record(event, key):
        log("card", dict(event=event, key=key))

    def visible(c):
        return a in (c["sender"], c["to"], "chair")

    if action == "list":
        return [public(c, now) for c in cards.values() if visible(c)]
    if action == "facts":
        return [f for f in facts.values() if visible(f)]
    if action in ("send", "publish", "cursor"):
        to = p["to"]
        require(a in s["agents"] and to in s["agents"] and to != a)
        if action == "cursor":
            return book.get("cursors", {}).get(dump([a, to]), 0)
        name = p["name"]
        require(identifier(name))
        key = dump([a, to, name])
        text = content(p["text"])
        if action == "publish":
            rev = number(p["revision"])
            source = content(p["source"])
            f = facts.setdefault(
                key, dict(sender=a, to=to, name=name, revision=0, history={})
            )
            old = f["history"].get(str(rev))
            if old:
                if (text, source) != (old["text"], old["source"]):
                    record("fact-conflict", key)
                    return "conflict"
                return "duplicate"
            f["history"][str(rev)] = dict(text=text, source=source, at=now)
            record("fact", key)
            if rev < f["revision"]:
                return "historical"
            f["revision"] = rev
            return "current"
        require(
            "work" in s["agents"][to]["permissions"]
            and "verify" in s["agents"][a]["permissions"]
        )
        seq = number(p["seq"])
        version = number(p["version"])
        uid = digest(
            [s.setdefault("workspace_id", secrets.token_hex(16)), key, version]
        )
        for c in cards.values():
            if (c["sender"], c["to"]) != (a, to):
                continue
            if c["id"] == uid or c["seq"] == seq:
                if c["id"] == uid and c["seq"] == seq and c["text"] == text:
                    return public(c, now)
                record("conflict", uid)
                return {"stage": "conflict"}
        if version > 1:
            previous = cards[digest([s["workspace_id"], key, version - 1])]
            require(previous["stage"] == "returned")
        c = cards[uid] = dict(
            id=uid,
            sender=a,
            to=to,
            name=name,
            seq=seq,
            version=version,
            text=text,
            stage="ready",
            created=now,
        )
        record("send", uid)
        return public(c, now)

    def receipt(c):
        require(c["stage"] == "saved" and digest(c["result"]) == c["proof"])
        c.update(stage="review", received=now)
        record("receipt", c["id"])
        stream = (c["sender"], c["to"])
        cursors = book.setdefault("cursors", {})
        pos = cursors.get(dump(stream), 0)
        done = {
            m["seq"]
            for m in cards.values()
            if (m["sender"], m["to"]) == stream and "received" in m
        }
        while pos + 1 in done:
            pos += 1
        cursors[dump(stream)] = pos

    def budget():
        starts = book.setdefault("starts", {})
        recent = [t for t in starts.get(a, []) if now - t < 60]
        if len(recent) >= s.get("wake_limit", 6):
            return False
        starts[a] = recent + [now]
        return True

    if action == "claim_review":
        for c in cards.values():
            if (
                c["sender"] == a
                and c["stage"] == "review"
                and c.get("review_until", 0) <= now
                and c.get("reviews", 0) < 3
            ):
                if not budget():
                    return {"state": "limited"}
                token = secrets.token_hex(16)
                c.update(
                    review_until=now + 120,
                    lease=digest(token),
                    reviews=c.get("reviews", 0) + 1,
                )
                record("claim_review", c["id"])
                return dict(public(c, now), token=token)
        return {"state": "idle"}

    if action == "claim":
        for c in cards.values():
            if c["to"] == a and c["stage"] == "saved":
                receipt(c)
                return dict(state="recovered", id=c["id"])
        for c in cards.values():
            if c["to"] == a and c["stage"] == "ready":
                if not budget():
                    return {"state": "limited"}
                token = secrets.token_hex(16)
                c.update(
                    stage="running",
                    until=now + 120,
                    lease=digest(token),
                    attempt=c.get("attempt", 0) + 1,
                )
                record("claim", c["id"])
                return dict(public(c, now), token=token)
        return {"state": "idle"}
    c = cards[p["id"]]
    require(visible(c))
    if action == "review":
        require(
            c["sender"] == a and c["stage"] == "review" and p["proof"] == c["proof"]
        )
        if "token" in p or c.get("review_until", 0) > now:
            require(
                now < c["review_until"]
                and secrets.compare_digest(c["lease"], digest(p["token"]))
            )
        c.pop("lease", None)
        require(type(p["accept"]) is bool)
        c.update(
            stage="accepted" if p["accept"] else "returned",
            review=content(p["reason"]),
            reviewed=now,
        )
    elif action == "recover":
        require(a == "chair" and public(c, now)["stage"] == "uncertain")
        require(number(p["attempt"]) == c["attempt"])
        evidence = content(p["evidence"])
        if p["decision"] == "not_run":
            c.update(stage="ready")
        else:
            require(p["decision"] == "confirmed")
            result = content(p["result"])
            require(digest(result) == p["proof"])
            c.update(stage="saved", result=result, proof=p["proof"])
            receipt(c)
        c.pop("lease", None)
        log(
            "card-recovery", dict(id=c["id"], evidence=evidence, decision=p["decision"])
        )
    elif action == "ack":
        require(a == c["to"] and c.get("proof") == p["proof"])
        if "received" not in c:
            receipt(c)
    else:
        require(
            action == "save"
            and c["to"] == a
            and c["stage"] == "running"
            and now < c["until"]
        )
        require(secrets.compare_digest(c["lease"], digest(p["token"])))
        result = content(p["result"])
        c.update(stage="saved", result=result, proof=digest(result))
        del c["lease"]
    record(action, c["id"])
    return public(c, now)


def once(root, key, command, review=False):
    """The adapter receives no credentials. It must echo the stable card ID."""
    require(command and Path(command[0]).is_absolute())

    def op(**p):
        return call(root, key, "card", p)

    job = op(action="claim_review" if review else "claim")
    if "state" in job:
        return job["state"]
    token = job.pop("token")
    with tempfile.TemporaryFile() as out:
        subprocess.run(
            command,
            input=dump(job).encode(),
            stdout=out,
            stderr=subprocess.DEVNULL,
            timeout=90,
            check=True,
        )
        out.seek(0)
        data = out.read(32769)
        require(len(data) <= 32768)
        reply = json.loads(data)
    require(type(reply) is dict and reply.get("id") == job["id"])
    if review:
        require(
            "accept" in reply
            and "reason" in reply
            and reply.get("proof") == job["proof"]
        )
        op(
            action="review",
            id=job["id"],
            token=token,
            proof=job["proof"],
            accept=reply["accept"],
            reason=reply["reason"],
        )
        return "reviewed"
    require("result" in reply)
    saved = op(action="save", id=job["id"], token=token, result=reply["result"])
    op(action="ack", id=job["id"], proof=saved["proof"])
    return "done"


def serve(root, key, command, review=False):
    while True:
        try:
            state = once(root, key, command, review)
        except (
            OSError,
            subprocess.SubprocessError,
            ValueError,
            RecursionError,
            sqlite3.OperationalError,
        ):
            state = "uncertain"
        if state in ("idle", "limited"):
            time.sleep(2)
        elif state == "uncertain":
            time.sleep(5)
