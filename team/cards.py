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
from .continuity import owner, visible, can_take, checkpoint, pack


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
    row["executor"] = owner(card)
    row["delivery"] = (
        "confirmed"
        if "seen" in card or "reviewed" in card
        else (
            "pending" if "received" in card else "local" if "result" in card else "none"
        )
    )
    if can_take(card, now):
        row["stage"] = "takeover"
    row["waiting"] = {
        "takeover": card.get("backup"),
        "review": row["sender"],
        "accepted": "",
        "returned": row["sender"],
        "uncertain": "chair",
    }.get(row["stage"], owner(card))
    if card.get("superseded"):
        row["waiting"] = ""
    return row


def process(s, a, p, now, log):
    book = s.setdefault("card_book", {})
    cards = book.setdefault("cards", {})
    from .continuity import link_versions

    link_versions(cards)
    facts = book.setdefault("facts", {})
    action = p["action"]

    def record(event, key):
        log("card", dict(event=event, key=key))

    if action == "team":
        # One request fans out atomically. Each participant sees only its own brief.
        members = p["members"]
        require(type(members) is dict and 2 <= len(members) <= 8)
        rows = []
        for member, role in members.items():
            require(type(role) is dict)
            row = process(
                s,
                a,
                dict(
                    action="send",
                    name=p["name"],
                    text=content(p["text"]) + "\n" + content(role["role"]),
                    to=member,
                    seq=role["seq"],
                    version=1,
                ),
                now,
                log,
            )
            require(row["stage"] != "conflict")
            rows.append(row)
        return rows
    if action == "board":
        from .continuity import summary
        from datetime import datetime

        counts, rows = summary(cards, a, str(datetime.fromtimestamp(now).date()), now)
        return dict(counts=counts, rows=rows)
    if action == "list":
        return [public(c, now) for c in cards.values() if visible(c, a)]
    if action == "facts":
        return [f for f in facts.values() if visible(f, a)]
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
        backup = p.get("backup")
        if backup is not None:
            require(
                backup in s["agents"]
                and backup not in (a, to)
                and "work" in s["agents"][backup]["permissions"]
                and p.get("replay_safe") is True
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
                if (
                    c["id"] == uid
                    and c["seq"] == seq
                    and c["text"] == text
                    and c.get("backup") == backup
                    and c.get("brief") == p.get("brief")
                ):
                    return public(c, now)
                record("conflict", uid)
                return {"stage": "conflict"}
        if version > 1:
            previous = cards[digest([s["workspace_id"], key, version - 1])]
            require(previous["stage"] == "returned")
            previous["superseded"] = uid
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
        if backup is not None:
            require("brief" in p)
            c["backup"] = backup
        if "brief" in p:
            checkpoint(c, p["brief"], now, author=a)
            c["brief"] = p["brief"]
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
            if owner(c) == a and c["stage"] == "saved":
                receipt(c)
                return dict(state="recovered", id=c["id"])
        for c in cards.values():
            taking = can_take(c, now) and c["backup"] == a
            if taking or (
                owner(c) == a and c["stage"] == "ready" and not can_take(c, now)
            ):
                if not budget():
                    return {"state": "limited"}
                if taking:
                    pack(c)
                    c.update(executor=a, taken=now)
                    record("takeover", c["id"])
                token = secrets.token_hex(16)
                c.update(
                    stage="running",
                    claimed=now,
                    until=now + 120,
                    lease=digest(token),
                    attempt=c.get("attempt", 0) + 1,
                )
                record("claim", c["id"])
                return dict(public(c, now), token=token)
        return {"state": "idle"}
    c = cards[p["id"]]
    require(visible(c, a))
    if action == "note":
        from .continuity import handover_note

        return handover_note(c, now)
    if action == "pack":
        return pack(c)
    if action == "seen":
        require(
            a == c["sender"] and c["stage"] == "review" and p["proof"] == c["proof"]
        )
        note = content(p["summary"])
        if "seen" in c:
            require(c["summary"] == note)
            return public(c, now)
        c.update(seen=now, summary=note)
    elif action == "review":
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
        require(a == owner(c) and c.get("proof") == p["proof"])
        if "received" not in c:
            receipt(c)
    else:
        require(
            action in ("save", "checkpoint", "resume", "renew", "handover")
            and owner(c) == a
            and c["stage"] == "running"
            and now < c["until"]
        )
        require(secrets.compare_digest(c["lease"], digest(p["token"])))
        if action == "resume":
            require(c.get("taken") and p["checksum"] == pack(c)["checksum"])
            c.update(resumed=c["attempt"], readback=content(p["summary"]))
            record("resume", c["id"])
            return public(c, now)
        pending = c.get("taken") is not None and c.get("resumed") != c["attempt"]
        if action == "renew":
            # A bridge can keep the claim while awaiting the agent's readback.
            # No submission rights before resume, and no unbounded extension.
            c["until"] = min(now + 120, c["claimed"] + 600) if pending else now + 120
            record("renew", c["id"])
            return c["until"]
        require(not pending)
        if action == "handover":
            require(c.get("backup") and not c.get("taken"))
            checkpoint(c, p["context"], now)
            c["until"] = now
            c.pop("lease", None)
            record("handover", c["id"])
            return public(c, now)
        if action == "checkpoint":
            checkpoint(c, p["context"], now)
            c["until"] = now + 120
            record("checkpoint", c["id"])
            return pack(c)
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
    if not review and job.get("taken"):
        job["handover"] = pack(job)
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
    if job.get("taken"):
        require("checksum" in reply and "summary" in reply)
        op(
            action="resume",
            id=job["id"],
            token=token,
            checksum=reply["checksum"],
            summary=reply["summary"],
        )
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
