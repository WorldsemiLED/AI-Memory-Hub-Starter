import json
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

from team.board import render
from team.cli import snapshot
from team.handoff import demo
from team.hub import call, init


class TestHandoff(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "team"
        self.keys = init(
            self.root,
            **json.loads(Path("team/example.json").read_text(encoding="utf-8"))
        )
        self.plan()

    def run_op(self, actor, op, **data):
        return call(self.root, self.keys[actor], op, data)

    def plan(self, items=("a", "b", "c")):
        return self.run_op(
            "B", "handoff", batch="p", action="plan", items=list(items), sender="A"
        )

    def step(self, action, text="red", version=1, who=None, **extra):
        return self.run_op(
            who or ("A" if action == "send" else "B"),
            "handoff",
            batch="p",
            item="a",
            version=version,
            action=action,
            sha256=sha256(text.encode()).hexdigest(),
            **extra
        )

    def row(self):
        return self.run_op("B", "view")["handoffs"]["p"]["items"]["a"]

    def test_count_is_not_coverage(self):
        result = demo()
        self.assertEqual(
            result["before"]["status"],
            {"a": "accepted", "b": "missing", "c": "rejected"},
        )
        self.assertEqual(result["before"]["duplicates"], 1)
        self.assertTrue(result["after"]["complete"])
        self.plan()
        self.assertEqual(len(self.run_op("A", "inbox")), 1)
        with self.assertRaises(ValueError):
            self.plan(["a"])

    def test_independent_review(self):
        self.step("send")
        for kwargs in [
            dict(action="accept"),
            dict(action="receive", text="wrong"),
            dict(action="receive", who="C"),
            dict(action="send", version=True),
        ]:
            with self.assertRaises(ValueError):
                self.step(**kwargs)
        self.step("receive")
        self.assertEqual(self.row()["status"], "received")
        with self.assertRaises(ValueError):
            self.step("accept", who="A")
        self.step("accept")
        self.step("accept")
        self.assertEqual(self.row()["status"], "accepted")

    def test_conflict_blocks_old_approval(self):
        for action in ("send", "receive", "accept"):
            self.step(action)
        self.step("send", "crimson")
        self.assertEqual(self.row()["status"], "conflict")
        self.assertEqual(self.row()["sha256"], sha256(b"red").hexdigest())
        with self.assertRaises(ValueError):
            self.step("accept")
        self.step("send", "red", 2)
        with self.assertRaises(ValueError):
            self.step("receive")
        self.assertEqual(self.row()["status"], "sent")

    def test_late_and_skipped_versions(self):
        self.step("send")
        self.step("reject", reason="bad")
        with self.assertRaises(ValueError):
            self.step("send", "green", 3)
        for action in ("send", "receive", "accept"):
            self.step(action, "green", 2)
        for action in ("send", "receive", "accept"):
            with self.assertRaises(ValueError):
                self.step(action)
        self.assertEqual(self.row()["version"], 2)
        self.assertEqual(self.row()["status"], "accepted")

    def test_parallel_replay(self):
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(self.step, ["send"] * 8))
        self.assertEqual(len(self.run_op("B", "inbox")), 1)
        self.assertEqual(self.row()["duplicates"], 7)
        board = render(snapshot(self.root, self.keys["chair"]))
        self.assertIn("0/3", board)
        self.assertNotIn(self.row()["sha256"], board)

    def test_offline_restart(self):
        cmd = [
            sys.executable,
            "hub.py",
            "team",
            "wait",
            "--agent",
            "B",
            "--root",
            str(self.root),
        ]
        with subprocess.Popen(
            cmd + ["--timeout", "5"], stdout=subprocess.PIPE
        ) as child:
            self.step("send")
            first = json.loads(child.communicate(timeout=10)[0])

        def restart():
            return json.loads(subprocess.check_output(cmd + ["--timeout", "0"]))

        self.assertEqual(restart(), first)
        self.run_op("B", "ack", id=first[0]["id"])
        self.assertEqual(restart(), [])
        self.assertEqual(self.row()["status"], "sent")
        self.step("receive")
        self.assertEqual(self.row()["status"], "received")
