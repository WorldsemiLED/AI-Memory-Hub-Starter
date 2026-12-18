"""Local team commands for the trusted operator."""

import argparse
import json
import os
import sqlite3
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path
from .board import render
from .handoff import summary
from .hub import call, dump, init, require
from .manage import candidate, assemble


def snapshot(root, key):
    view = call(root, key, "view")
    board = call(root, key, "card", {"action": "board"})
    daily = call(root, key, "daily")
    daily["card_counts"] = board["counts"]
    return dict(
        task_cards=board["rows"],
        wakes=call(root, key, "wake_status"),
        handoffs={
            name: dict(summary(batch), items=batch["items"])
            for name, batch in view.get("handoffs", {}).items()
        },
        phase=view["phase"],
        lead=view["lead"],
        online=sorted(
            k
            for k, v in view["agents"].items()
            if time.time() - v["last"] < view["ttl"]
        ),
        jobs={
            name: dict(
                owner=j["owner"],
                epoch=j["epoch"],
                reviewer=j["approved"],
                pending=j.get("pending", False),
                open_issues=sum("resolution" not in i for i in j.get("issues", [])),
            )
            for name, j in view["jobs"].items()
        },
        daily=daily,
    )


def write_local(root, name, content):
    target = root / name
    if (
        target.is_file()
        and not target.is_symlink()
        and target.read_text(encoding="utf-8") == content
    ):
        return
    with tempfile.NamedTemporaryFile(
        dir=root, mode="w", encoding="utf-8", delete=False
    ) as f:
        f.write(content)
    os.replace(f.name, target)


def publish(root, key, day):
    report = call(root, key, "daily", {"day": day})
    write_local(
        root,
        "daily-" + report["day"] + ".json",
        json.dumps(report, ensure_ascii=False, indent=2),
    )
    return report


def demo():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp) / "trial"
        keys = init(
            root,
            "Check packing",
            {
                a: dict(skills={"qa": n}, permissions=["work", "verify"])
                for a, n in zip("AB", [2, 1])
            },
            {"packing": ["qa", []]},
        )

        def action(a, op, **data):
            return call(root, keys[a], op, data)

        for a in "AB":
            action(a, "heartbeat")
            action(a, "propose", text="Count full boxes and remainder")
        for a, b in ("AB", "BA"):
            action(a, "review", comments={b: "Check by multiplication"}, vote=b)
        action("chair", "tick")
        action(
            "A",
            "journal",
            id="q1",
            topic="packing",
            status="help",
            to="B",
            text="Check 875 items in boxes of 32",
        )
        message = action("B", "inbox")[-1]
        action("A", "submit", job="packing", epoch=1, text="27 boxes, 11 left")
        action(
            "B",
            "verify",
            job="packing",
            epoch=1,
            text="27 * 32 + 11 = 875",
            accept=True,
        )
        action("B", "ack", id=message["id"])
        action(
            "B",
            "journal",
            id="b1",
            topic="packing",
            status="reported",
            text="Recomputed",
        )
        action(
            "A",
            "journal",
            id="q2",
            topic="packing",
            status="reported",
            text="Review received",
        )
        return snapshot(root, keys["chair"])


def run(argv):
    cli = argparse.ArgumentParser(prog="hub.py team", description=__doc__)
    cli.add_argument(
        "command",
        choices="takeover-demo recover-card card-reviewer card-worker reconcile worker handoff-demo digest wait demo init act board daily watch tick audit transfer resolve candidate merge".split(),
    )
    cli.add_argument(
        "--root", type=Path, default=Path.home() / ".ai-memory-hub" / "team"
    )
    cli.add_argument(
        "--spec", type=Path, default=Path(__file__).with_name("example.json")
    )
    cli.add_argument("--day", default="")
    cli.add_argument("--agent")
    cli.add_argument("--op")
    cli.add_argument("--stdin", action="store_true", help="read one JSON object")
    cli.add_argument("--timeout", type=int, default=30)
    cli.add_argument("--adapter", nargs=argparse.REMAINDER)
    args = cli.parse_args(argv)
    root = args.root
    cmd = args.command
    try:
        if cmd == "takeover-demo":
            from .continuity import demo as takeover

            result = takeover()
        elif cmd == "handoff-demo":
            from .handoff import demo as exercise

            result = exercise()
        elif cmd == "digest":
            from .handoff import digest

            result = digest(sys.stdin.buffer)
        elif cmd == "demo":
            result = demo()
        elif cmd == "init":
            init(root, **json.loads(args.spec.read_text(encoding="utf-8")))
            result = {"created": str(root)}
        else:
            actor = (
                args.agent
                if cmd in ("act", "wait", "worker", "card-worker", "card-reviewer")
                else "chair"
            )
            require(
                actor
                and actor.isidentifier()
                and (
                    cmd not in ("act", "wait", "worker", "card-worker", "card-reviewer")
                    or actor.casefold() != "chair"
                )
            )
            key = (root / (actor + ".key")).read_text(encoding="ascii")
            data = json.load(sys.stdin) if args.stdin else {}
            if cmd == "recover-card":
                result = call(root, key, "card", dict(data, action="recover"))
            elif cmd in ("card-worker", "card-reviewer"):
                from .cards import serve

                require(args.adapter and Path(args.adapter[0]).is_absolute())
                serve(root, key, args.adapter, review=cmd == "card-reviewer")
            elif cmd == "worker":
                from .worker import serve

                require(args.adapter and Path(args.adapter[0]).is_absolute())
                serve(root, key, args.adapter)
            elif cmd == "wait":
                require(0 <= args.timeout <= 3600)
                until = time.monotonic() + args.timeout
                while True:
                    result = call(root, key, "inbox")
                    remaining = until - time.monotonic()
                    if result or remaining <= 0:
                        break
                    time.sleep(min(remaining, 0.25))
            elif cmd == "reconcile":
                result = call(root, key, "wake", dict(data, action="reconcile"))
            elif cmd == "act":
                require(args.op)
                result = call(root, key, args.op, data)
            elif cmd == "watch":
                last = None
                while True:
                    call(root, key, "tick")
                    current = datetime.now().date()
                    if last and last != current:
                        publish(root, key, str(last))
                    publish(root, key, str(current))
                    write_local(root, "board.html", render(snapshot(root, key)))
                    last = current
                    time.sleep(5)
            elif cmd == "daily":
                result = publish(root, key, args.day)
            elif cmd == "board":
                result = snapshot(root, key)
                write_local(root, "board.html", render(result))
            elif cmd == "candidate":
                result = candidate(root)
            elif cmd == "merge":
                result = assemble(root)
            else:
                result = call(root, key, cmd, data)
        print(result if isinstance(result, str) else dump(result))
        return 0
    except KeyboardInterrupt:
        return 0
    except (ValueError, KeyError, TypeError, OSError, sqlite3.Error):
        print(
            "Check team directory, role, input and current phase / 请检查目录、角色、参数和阶段",
            file=sys.stderr,
        )
        return 1
