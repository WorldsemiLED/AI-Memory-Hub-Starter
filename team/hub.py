"""Single project per private directory. No external side effects."""

from datetime import datetime
import json, sqlite3, time, secrets, hashlib, os
from pathlib import Path
from contextlib import closing


def dump(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True)


def require(ok):
    if not ok:
        raise ValueError("invalid state, permission or lease")


def init(
    root,
    goal,
    agents,
    jobs,
    ttl=30,
    lead=None,
    deliveries=None,
    wake_limit=6,
    wake_depth=4,
    wake_handoffs=False,
):
    require(type(wake_handoffs) is bool)
    require(type(wake_limit) is int and 1 <= wake_limit <= 24)
    require(type(wake_depth) is int and 0 <= wake_depth <= 40)
    from .handoff import identifier

    deliveries = {} if deliveries is None else deliveries
    require(type(deliveries) is dict and set(deliveries) <= set(jobs))
    for batches in deliveries.values():
        require(
            type(batches) is list
            and batches
            and all(map(identifier, batches))
            and len(set(batches)) == len(batches)
        )
    require(lead is None or lead in agents)
    require(len(agents) >= 2 and jobs and ttl >= 1 and "chair" not in agents)
    require(len({a.casefold() for a in [*agents, "chair"]}) == len(agents) + 1)
    require(sum("verify" in v["permissions"] for v in agents.values()) >= 2)
    seen = set()
    for name, (skill, deps) in jobs.items():
        require(
            set(deps) <= seen
            and sum(
                skill in a["skills"] and "work" in a["permissions"]
                for a in agents.values()
            )
            >= 2
        )
        seen.add(name)
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    keys = {a: secrets.token_urlsafe(32) for a in [*agents, "chair"]}
    for a in keys:
        require(a.isidentifier())
        f = root / (a + ".key")
        f.touch(mode=0o600, exist_ok=False)
        f.write_text(keys[a])
    s = dict(
        goal=goal,
        wake_depth=wake_depth,
        wake_handoffs=wake_handoffs,
        wake_limit=wake_limit,
        workspace_id=secrets.token_hex(16),
        lead=lead,
        revision=0,
        agents={a: dict(v, last=0, score=0, failures=0) for a, v in agents.items()},
        phase="propose",
        plans={},
        reviews={},
        messages=[],
        jobs={
            n: dict(
                skill=k,
                deps=d,
                requires=deliveries.get(n, []),
                epoch=0,
                owner=None,
                checkpoint=None,
                versions=[],
                approved=None,
                failed=[],
            )
            for n, (k, d) in jobs.items()
        },
        ttl=ttl,
    )
    with closing(sqlite3.connect(root / "state.sqlite")) as db, db:
        db.executescript(
            "create table state(body text);create table events(id integer primary key,at real,actor text,op text,data text);create table auth(digest text primary key,actor text);"
        )
        db.executemany(
            "insert into auth values(?,?)",
            [(hashlib.sha256(k.encode()).hexdigest(), a) for a, k in keys.items()],
        )
        db.execute("insert into state values(?)", (dump(s),))
        db.execute(
            "insert into events(at,actor,op,data) values(?,?,?,?)",
            (time.time(), "chair", "create", dump(s)),
        )
    return keys


def call(root, key, op, p=None):
    p = {} if p is None else p
    require(type(p) == dict and len(dump(p)) < 32768)
    with closing(
        sqlite3.connect(
            (root / "state.sqlite").resolve().as_uri() + "?mode=rw",
            uri=True,
            timeout=10,
        )
    ) as db, db:
        db.execute("begin immediate")
        row = db.execute(
            "select actor from auth where digest=?",
            (hashlib.sha256(key.encode()).hexdigest(),),
        ).fetchone()
        a = row[0] if row else "?"

        def log(action, data):
            db.execute(
                "insert into events(at,actor,op,data) values(?,?,?,?)",
                (time.time(), a, action, dump(data)),
            )

        s = json.loads(db.execute("select body from state").fetchone()[0])
        now = time.time()
        agents = s["agents"]
        jobs = s["jobs"]
        ttl = s["ttl"]

        def msg(to, body):
            s["messages"].append(
                dict(id=len(s["messages"]), sender=a, to=to, body=body, ack=[])
            )

        try:
            require(row and type(op) == str)
            if op in ("journal", "daily"):
                from .journal import process

                return process(db, s, a, op, p, now, log)
            if op == "audit":
                require(a == "chair")
                return [
                    dict(id=i, at=t, actor=u, op=o, data=json.loads(d))
                    for i, t, u, o, d in db.execute("select * from events order by id")
                ]
            if op == "card":
                from .cards import process

                result = process(s, a, p, now, log)
                if p["action"] not in (
                    "list",
                    "facts",
                    "cursor",
                    "note",
                    "pack",
                    "board",
                ) and result != {"state": "idle"}:
                    db.execute("update state set body=?", (dump(s),))
                return result
            if op == "view":
                s.pop("card_book", None)
                if s["phase"] == "propose":
                    s["plans"] = {k: v for k, v in s["plans"].items() if k == a}
                s["messages"] = [
                    m for m in s["messages"] if m["to"] in ("*", a) or m["sender"] == a
                ]
                return s
            if op == "inbox":
                require(a in agents)
                return [m for m in s["messages"] if m["to"] == a and a not in m["ack"]]
            if op == "wake_status":
                from .wake import status

                require(a == "chair")
                return [
                    dict(
                        id=m["id"],
                        to=m["to"],
                        sender=m["sender"],
                        state=status(m, now),
                        tries=m["wake"]["tries"],
                        key=m["wake"]["digest"],
                    )
                    for m in s["messages"]
                    if "wake" in m
                ]
            if op == "wake":
                from .wake import process

                require(a in agents or (a == "chair" and p["action"] == "reconcile"))
                result = process(s, a, p, now, msg)
                if result not in ({"state": "idle"}, {"state": "limited"}):
                    log(
                        "wake",
                        dict(
                            action=p["action"],
                            evidence=p.get("evidence") if a == "chair" else None,
                            decision=p.get("decision") if a == "chair" else None,
                            id=(
                                result.get("id")
                                if type(result) is dict
                                else p.get("id", result)
                            ),
                        ),
                    )
                    db.execute("update state set body=?", (dump(s),))
                return result
            if op == "handoff":
                from .handoff import process

                require(a in agents)

                def notify(to, event):
                    if s.get("wake_handoffs") and to != a:
                        from .wake import enqueue

                        enqueue(
                            s,
                            a,
                            to,
                            "event." + str(len(s["messages"])),
                            dump({k: v for k, v in event.items() if k != "items"}),
                            msg,
                        )
                    else:
                        msg(to, event)

                if not process(s, a, p, now, notify):
                    return True
                if (
                    p["action"] == "send"
                    and s["handoffs"][p["batch"]]["items"][p["item"]]["status"]
                    == "conflict"
                ):
                    from .handoff import invalidate

                    invalidate(s, p["batch"], msg)
            elif op in ("transfer", "delegate", "invite", "flag", "respond", "resolve"):
                note = p["text"]
                require(isinstance(note, str) and note.strip() and s["phase"] == "work")
                if op == "invite":
                    target = p["to"]
                    rid = p["request_id"]
                    require(
                        a in agents
                        and target in agents
                        and target != a
                        and isinstance(rid, str)
                        and 0 < len(rid.strip()) <= 128
                    )
                    for m in s["messages"]:
                        if m["sender"] == a and m.get("request_id") == rid:
                            require(m["to"] == target and m["body"] == note)
                            return True
                    msg(target, note)
                    s["messages"][-1]["request_id"] = rid
                elif op in ("transfer", "delegate"):
                    target = p["to"]
                    lead = s.get("lead")
                    require(
                        target in agents
                        and now - agents[target]["last"] < ttl
                        and p["revision"] == s.get("revision", 0)
                    )
                    if op == "transfer":
                        require(a == "chair" and target != lead)
                        moves = p.get("jobs", {})
                    else:
                        require(a == "chair" or a == lead)
                        moves = {p["job"]: p["epoch"]}
                    require(type(moves) == dict and len(moves) <= 1)
                    for name, epoch in moves.items():
                        j = jobs[name]
                        require(
                            j["owner"]
                            and j["owner"] != target
                            and (op == "delegate" or j["owner"] == lead)
                        )
                        require(
                            not j["approved"]
                            and not j.get("pending")
                            and j["epoch"] == epoch
                        )
                        require(
                            "work" in agents[target]["permissions"]
                            and j["skill"] in agents[target]["skills"]
                        )
                        require(
                            not any(
                                x["owner"] == target
                                and not x["approved"]
                                and not x.get("pending")
                                for x in jobs.values()
                            )
                        )
                        msg(j["owner"], "移交 " + name + " → " + target)
                        j.update(owner=target, epoch=epoch + 1, until=now + ttl)
                    if op == "transfer":
                        s["lead"] = target
                        msg("*", "负责人变更 → " + target)
                    s["revision"] = p["revision"] + 1
                    msg(target, dict(action=op, jobs=list(moves), note=note))
                else:
                    j = jobs[p["job"]]
                    owner = j["owner"]
                    require(owner and not j["approved"] and j["epoch"] == p["epoch"])
                    issues = j.setdefault("issues", [])
                    if op == "flag":
                        require(a != owner and "verify" in agents[a]["permissions"])
                        issues.append(dict(by=a, text=note))
                        msg(owner, dict(job=p["job"], issue=len(issues) - 1, text=note))
                    else:
                        require(type(p["issue"]) == int and p["issue"] >= 0)
                        issue = issues[p["issue"]]
                        require("resolution" not in issue)
                        if op == "respond":
                            require(
                                a == owner and (j.get("pending") or now < j["until"])
                            )
                            issue.update(response=note, responder=a)
                            msg(
                                issue["by"],
                                dict(job=p["job"], issue=p["issue"], response=note),
                            )
                        else:
                            require(
                                a in (issue["by"], "chair")
                                and a != owner
                                and "response" in issue
                                and a != issue["responder"]
                            )
                            issue.update(resolution=note, resolved_by=a)
                            msg(
                                owner,
                                dict(job=p["job"], issue=p["issue"], resolution=note),
                            )
            elif op == "tick":
                require(a == "chair")
                if s["phase"] == "work":
                    for n, j in jobs.items():
                        if j["approved"] or j.get("pending"):
                            continue
                        if j["owner"] and j["until"] <= now:
                            old = j["owner"]
                            agents[old]["failures"] += 1
                            j["failed"].append(old)
                            j["owner"] = None
                            log("timeout", dict(job=n, old=old, epoch=j["epoch"]))
                            msg("*", n + " 超时 " + old)
                        if j["owner"] or not all(
                            jobs[d]["approved"] for d in j["deps"]
                        ):
                            continue
                        pool = [
                            k
                            for k, v in agents.items()
                            if "work" in v["permissions"]
                            and j["skill"] in v["skills"]
                            and now - v["last"] < ttl
                            and not any(
                                x["owner"] == k
                                and not x["approved"]
                                and not x.get("pending")
                                for x in jobs.values()
                            )
                        ]
                        if not pool:
                            continue
                        who = min(
                            pool,
                            key=lambda k: (
                                k in j["failed"],
                                -agents[k]["skills"][j["skill"]]
                                - agents[k]["score"]
                                + agents[k]["failures"],
                                k,
                            ),
                        )
                        j.update(owner=who, epoch=j["epoch"] + 1, until=now + ttl)
                        log(
                            "assign",
                            dict(
                                job=n,
                                owner=who,
                                epoch=j["epoch"],
                                checkpoint=j["checkpoint"],
                            ),
                        )
                        msg(who, "接手 " + n)
                else:
                    return None
            else:
                require(a in agents)
                v = agents[a]
                phase = s["phase"]

                def body():
                    b = p["text"]
                    require(isinstance(b, str) and b.strip())
                    return b

                if op == "heartbeat":
                    v["last"] = now
                elif op == "send":
                    require(
                        phase != "propose" and (p["to"] == "*" or p["to"] in agents)
                    )
                    msg(p["to"], body())
                elif op == "ack":
                    m = s["messages"][p["id"]]
                    require(
                        "wake" not in m and m["to"] in ("*", a) and m["id"] == p["id"]
                    )
                    if a not in m["ack"]:
                        m["ack"].append(a)
                elif op == "propose":
                    require(phase == "propose" and a not in s["plans"])
                    s["plans"][a] = body()
                    if len(s["plans"]) == len(agents):
                        s["phase"] = "review"
                elif op == "review":
                    require(
                        phase == "review"
                        and a not in s["reviews"]
                        and set(p["comments"]) == set(agents) - {a}
                        and all(
                            isinstance(x, str) and x.strip()
                            for x in p["comments"].values()
                        )
                        and p["vote"] in agents
                        and p["vote"] != a
                    )
                    s["reviews"][a] = dict(comments=p["comments"], vote=p["vote"])
                    if len(s["reviews"]) == len(agents):
                        votes = {
                            k: sum(r["vote"] == k for r in s["reviews"].values())
                            for k in agents
                        }
                        winner = min(agents, key=lambda k: (-votes[k], k))
                        s.update(
                            phase="work",
                            decision=dict(
                                winner=winner, votes=votes, plan=s["plans"][winner]
                            ),
                        )
                        msg("*", s["decision"])
                elif op in ("save", "submit", "verify", "release"):
                    j = jobs[p["job"]]
                    require(
                        phase == "work"
                        and not j["approved"]
                        and j["epoch"] == p["epoch"]
                        and j["owner"]
                    )
                    if op == "submit" or (op == "verify" and p["accept"]):
                        from .handoff import manifests

                        frozen = manifests(s, j)
                        if op == "verify":
                            require(frozen == j["versions"][-1].get("deliveries", {}))
                        require(
                            all("resolution" in issue for issue in j.get("issues", []))
                        )
                    if op == "release":
                        require(a == j["owner"] and not j.get("pending") and body())
                        j["failed"].append(a)
                        v["failures"] += 1
                        j["owner"] = None
                    elif op == "verify":
                        require(
                            "verify" in v["permissions"]
                            and j.get("pending")
                            and a != j["owner"]
                            and type(p["accept"]) == bool
                        )
                        j["versions"][-1].update(
                            verified_day=str(datetime.fromtimestamp(now).date()),
                            reviewer=a,
                            comment=body(),
                            accepted=p["accept"],
                        )
                        j["pending"] = False
                        if p["accept"]:
                            j["approved"] = a
                            agents[j["owner"]]["score"] += 1
                            if all(x["approved"] for x in jobs.values()):
                                s["phase"] = "done"
                                msg("*", "全部成果已交叉审核")
                        else:
                            j["owner"] = None
                    else:
                        require(
                            a == j["owner"]
                            and now < j["until"]
                            and not j.get("pending")
                            and "work" in v["permissions"]
                        )
                        if op == "save":
                            require(
                                type(p["percent"]) == int
                                and 0 < p["percent"] < 100
                                and (
                                    not j["checkpoint"]
                                    or p["percent"] > j["checkpoint"]["percent"]
                                )
                            )
                            j.update(
                                checkpoint=dict(
                                    author=a, text=body(), percent=p["percent"]
                                ),
                                until=now + ttl,
                            )
                        else:
                            b = body()
                            j["versions"].append(
                                dict(
                                    author=a,
                                    text=b,
                                    deliveries=frozen,
                                    sha256=hashlib.sha256(b.encode()).hexdigest(),
                                    epoch=j["epoch"],
                                )
                            )
                            j["pending"] = True
                    msg("*", p["job"] + " " + op)
                else:
                    raise ValueError()
        except (KeyError, TypeError, IndexError, ValueError):
            db.rollback()
            log(
                "denied",
                (
                    op
                    if op
                    in [
                        "save",
                        "verify",
                        "submit",
                        "send",
                        "propose",
                        "review",
                        "tick",
                        "audit",
                    ]
                    else "other"
                ),
            )
            db.commit()
            raise ValueError("denied")
        if op != "tick":
            log(op, p)
        db.execute("update state set body=?", (dump(s),))
        return True
