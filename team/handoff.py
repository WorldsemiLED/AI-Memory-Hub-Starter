"""Local delivery ledger. Store digests only, never follow paths or URLs."""

import re
from .hub import require


def identifier(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[\w.-]{1,64}", value))


def summary(batch):
    items = batch["items"]
    pending = {k: v["next"] for k, v in items.items() if v["next"]}
    return {
        "pending": pending,
        "complete": not pending,
        "accepted": len(items) - len(pending),
        "total": len(items),
    }


def process(state, actor, p, now, msg):
    batches = state.setdefault("handoffs", {})
    name, action = p["batch"], p["action"]
    require(identifier(name))
    common = {"batch", "action"}
    if action == "plan":
        sender, ids = p["sender"], p["items"]
        require(set(p) == common | {"sender", "items"})
        require(sender != actor and "work" in state["agents"][sender]["permissions"])
        require("verify" in state["agents"][actor]["permissions"])
        require(
            type(ids) is list
            and 0 < len(ids) <= 128
            and all(map(identifier, ids))
            and len(set(ids)) == len(ids)
        )
        if name in batches:
            old = batches[name]
            require(
                old["sender"] == sender
                and old["reviewer"] == actor
                and set(old["items"]) == set(ids)
            )
            return False
        batches[name] = dict(
            sender=sender,
            reviewer=actor,
            items={
                i: dict(
                    version=0,
                    status="missing",
                    next=sender,
                    updated=now,
                    duplicates=0,
                    conflicts=[],
                )
                for i in ids
            },
        )
        msg(sender, dict(batch=name, action="plan", items=ids))
        return True

    batch = batches[name]
    sender, reviewer = batch["sender"], batch["reviewer"]
    item, version, sha = p["item"], p["version"], p["sha256"]
    require(type(version) is int and version > 0)
    require(isinstance(sha, str) and re.fullmatch("[0-9a-f]{64}", sha))
    fields = common | {"item", "version", "sha256"}
    require(set(p) == (fields | {"reason"} if action == "reject" else fields))
    row = batch["items"][item]
    current, status = row["version"], row["status"]
    if action == "send":
        require(actor == sender)
        if version == current:
            if sha == row["sha256"]:
                row["duplicates"] += 1
                return True
            if sha in row["conflicts"]:
                return False
            row["conflicts"].append(sha)
            row.update(status="conflict", next=sender)
            msg(sender, dict(batch=name, item=item, action="conflict", version=version))
        else:
            require(
                version == current + 1 and status in ("missing", "rejected", "conflict")
            )
            row.update(
                version=version,
                sha256=sha,
                status="sent",
                next=reviewer,
                conflicts=[],
                reason="",
            )
        target = reviewer
    else:
        require(actor == reviewer and version == current and sha == row["sha256"])
        if action == "receive":
            if status in ("received", "accepted", "rejected"):
                return False
            require(status == "sent")
            row.update(status="received")
        elif action == "accept":
            if status == "accepted":
                return False
            require(status == "received")
            row.update(status="accepted", next=None)
        elif action == "reject":
            reason = p["reason"]
            require(
                isinstance(reason, str)
                and 0 < len(reason.strip()) <= len(reason) <= 256
            )
            if status == "rejected":
                require(row["reason"] == reason)
                return False
            require(status in ("sent", "received"))
            row.update(status="rejected", next=sender, reason=reason)
        else:
            raise ValueError()
        target = sender
    row["updated"] = now
    msg(target, dict(batch=name, item=item, version=version, status=row["status"]))
    return True


def digest(stream):
    from hashlib import sha256

    h = sha256()
    for chunk in iter(lambda: stream.read(65536), b""):
        h.update(chunk)
    return h.hexdigest()


def demo():
    from io import BytesIO
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from .hub import call, init

    with TemporaryDirectory() as tmp:
        root = Path(tmp) / "project"
        keys = init(
            root,
            "Sample",
            {
                a: dict(permissions=["work", "verify"], skills={"test": 1})
                for a in ("A", "B")
            },
            {"check": ["test", []]},
        )

        def act(actor, action, **fields):
            call(
                root,
                keys[actor],
                "handoff",
                dict(batch="sample", action=action, **fields),
            )

        def progress():
            batch = call(root, keys["B"], "view")["handoffs"]["sample"]
            return dict(
                summary(batch),
                status={k: v["status"] for k, v in batch["items"].items()},
                duplicates=sum(i["duplicates"] for i in batch["items"].values()),
            )

        act("B", "plan", sender="A", items=["a", "b", "c"])

        def delivery(item, version, text, ok=True, repeat=False):
            fields = dict(
                item=item, version=version, sha256=digest(BytesIO(text.encode()))
            )
            act("A", "send", **fields)
            if repeat:
                act("A", "send", **fields)
            act("B", "receive", **fields)
            if ok:
                act("B", "accept", **fields)
            else:
                act("B", "reject", reason="incorrect colour", **fields)

        delivery("a", 1, "red", repeat=True)
        delivery("c", 1, "purple", False)
        before = progress()
        delivery("b", 1, "green")
        delivery("c", 2, "blue")
        return dict(before=before, after=progress())


def manifests(state, job):
    """Freeze only required accepted bytes, not mutable retry counters."""
    result = {}
    for batch in job.get("requires", []):
        items = state["handoffs"][batch]["items"]
        require(items and all(row["status"] == "accepted" for row in items.values()))
        result[batch] = {k: [row["version"], row["sha256"]] for k, row in items.items()}
    return result


def invalidate(state, batch, msg):
    """A late conflict also invalidates consumers of the old artifact."""
    jobs = state["jobs"]
    affected = {k for k, j in jobs.items() if batch in j.get("requires", [])}
    while True:
        more = {
            k for k, j in jobs.items() if affected.intersection(j["deps"])
        } - affected
        if not more:
            break
        affected.update(more)
    for name in sorted(affected):
        j = jobs[name]
        if not (j["owner"] or j["approved"] or j.get("pending")):
            continue
        if j["approved"]:
            state["agents"][j["owner"]]["score"] -= 1
        j.update(approved=None, owner=None, pending=False, checkpoint=None)
        state["phase"] = "work"
        msg("*", dict(job=name, conflict=batch))
