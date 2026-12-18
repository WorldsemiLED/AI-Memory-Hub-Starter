import json
import sys
import unittest
import tempfile
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from team.hub import call, init
from team.worker import once
from team.manage import candidate, assemble
from team.cli import snapshot
from team.board import render


class Wake(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "project"
        self.keys = init(
            self.root,
            deliveries={"成本": ["audit"]},
            wake_limit=24,
            wake_depth=40,
            **json.loads(Path("team/example.json").read_text(encoding="utf-8"))
        )
        self.adapter = [sys.executable, "examples/countdown.py"]

    def op(self, a, operation="wake", **p):
        return call(self.root, self.keys[a], operation, p)

    def send(self, name="task", text="1"):
        return self.op("A", action="send", name=name, to="B", text=text)

    def test_twenty_rounds(self):
        self.send(text="40")
        with patch("team.hub.time.time", return_value=1000):
            for a in "BA" * 20 + "B":
                self.assertEqual(once(self.root, self.keys[a], self.adapter), "done")
        self.assertEqual(self.op("chair", "wake_status")[-1]["id"], 40)
        self.assertFalse(self.op("A", "inbox") or self.op("B", "inbox"))
        self.assertIn("自动唤醒", render(snapshot(self.root, self.keys["chair"])))

    def test_race(self):
        with ThreadPoolExecutor(8) as pool:
            self.assertEqual(set(pool.map(lambda _: self.send(), range(16))), {0})
            claims = list(pool.map(lambda _: self.op("B", action="claim"), range(8)))
        self.assertEqual(sum("token" in j for j in claims), 1)
        with self.assertRaises(ValueError):
            self.send(text="different")
        with self.assertRaises(ValueError):
            self.op("B", "ack", id=0)
        self.assertEqual(self.op("C", action="claim"), {"state": "idle"})

    def test_restart_and_stale_token(self):
        self.send()
        with patch("team.hub.time.time", return_value=1000):
            first = self.op("B", action="claim", idempotent=True)
        with patch("team.hub.time.time", return_value=1091):
            second = self.op("B", action="claim")
            self.assertEqual(second["key"], first["key"])
            for a, t in [("B", first["token"]), ("A", second["token"])]:
                with self.assertRaises(ValueError):
                    self.op(a, action="finish", token=t, id=0)
            self.op("B", action="finish", token=second["token"], id=0, reply="ok")
            self.assertEqual(self.send(), 0)
            self.assertEqual(len(self.op("A", "inbox")), 1)
            self.assertNotIn(second["token"], str(self.op("chair", "audit")))

    def test_rollback(self):
        self.send()
        claim = self.op("B", action="claim")
        with sqlite3.connect(self.root / "state.sqlite") as db:
            db.execute(
                "create trigger fault before update on state begin select raise(abort,'fault'); end"
            )
            with self.assertRaises(sqlite3.IntegrityError):
                self.op("B", action="finish", id=0, token=claim["token"], reply="back")
            db.execute("drop trigger fault")
        db.close()
        self.assertEqual(len(self.op("B", "inbox")), 1)
        self.assertEqual(self.op("A", "inbox"), [])
        self.op("B", action="finish", id=0, token=claim["token"], reply="back")
        self.assertEqual(len(self.op("A", "inbox")), 1)

    def test_limit(self):
        with patch("team.hub.time.time", return_value=1000):
            for i in range(25):
                self.send(str(i))
                j = self.op("B", action="claim")
            self.assertEqual(j, {"state": "limited"})
        with patch("team.hub.time.time", return_value=1061):
            self.assertEqual(self.op("B", action="claim")["id"], 24)

    def test_bad_handler(self):
        self.send()
        for t in (1000, 1003, 1008):
            with patch("team.hub.time.time", return_value=t):
                self.assertEqual(
                    once(
                        self.root,
                        self.keys["B"],
                        [sys.executable, "-c", "import sys;sys.exit(75)"],
                    ),
                    "failed",
                )
                self.assertEqual(self.op("B", action="claim"), {"state": "idle"})
        self.assertEqual(self.op("chair", "wake_status")[0]["state"], "blocked")
        self.assertTrue(self.op("B", "inbox"))

    def test_gate(self):
        for a in "ABC":
            self.op(a, "heartbeat")
            self.op(a, "propose", text=a)
        for a in "ABC":
            self.op(
                a,
                "review",
                vote="B" if a == "A" else "A",
                comments={b: "ok" for b in "ABC" if b != a},
            )
        self.op("chair", "tick")
        self.op(
            "B", "handoff", action="plan", batch="audit", sender="A", items=["audio"]
        )
        p = dict(batch="audit", item="audio", sha256="a" * 64, version=1)
        self.op("A", "handoff", action="send", **p)
        self.op("B", "handoff", action="receive", **p)
        with self.assertRaises(ValueError):
            self.op("A", "submit", job="成本", epoch=1, text="ready")
        self.op("B", "handoff", action="accept", **p)
        for name in ["成本", "风险"]:
            self.op("chair", "tick")
            j = self.op("A", "view")["jobs"][name]
            self.op(j["owner"], "submit", job=name, epoch=j["epoch"], text="ready")
            self.op(
                "B" if j["owner"] != "B" else "A",
                "verify",
                job=name,
                epoch=j["epoch"],
                accept=True,
                text="ok",
            )
        self.assertIn("a" * 64, assemble(self.root))
        p["sha256"] = "b" * 64
        self.op("A", "handoff", action="send", **p)
        self.assertFalse(self.op("A", "view")["jobs"]["风险"]["approved"])
        for op in (assemble, candidate):
            with self.assertRaises(ValueError):
                op(self.root)

    def test_uncertain(self):
        self.send()
        with patch("team.hub.time.time", return_value=1000):
            j = self.op("B", action="claim")
        with patch("team.hub.time.time", return_value=1085):
            self.op("B", action="renew", id=0, token=j["token"])
        with patch("team.hub.time.time", return_value=1100):
            self.assertEqual(self.op("chair", "wake_status")[0]["state"], "running")
        self.assertEqual(self.op("B", action="claim"), {"state": "idle"})
        self.assertEqual(self.op("chair", "wake_status")[0]["state"], "uncertain")
        data = dict(
            action="reconcile",
            key=j["key"],
            attempt=1,
            id=0,
            evidence="external lookup negative",
            decision="not_run",
        )
        with self.assertRaises(ValueError):
            self.op("B", **data)
        self.op("chair", **data)
        j2 = self.op("B", action="claim")
        self.assertEqual(j2["attempt"], 2)
        self.op("B", action="fail", reason="unknown", id=0, token=j2["token"])
        with self.assertRaises(ValueError):
            self.op("chair", **data)
        self.op(
            "chair",
            **dict(data, attempt=2, decision="confirmed", evidence="remote receipt")
        )
        self.assertFalse(self.op("B", "inbox"))

    def test_bad_output_never_repeated(self):
        self.send()
        for result in ["failed", "idle"]:
            self.assertEqual(
                once(self.root, self.keys["B"], [sys.executable, "-c", 'print("{}")']),
                result,
            )
        self.assertEqual(self.op("chair", "wake_status")[0]["state"], "uncertain")

    def test_cli_restart(self):
        import subprocess, time

        def start(a):
            return subprocess.Popen(
                [
                    sys.executable,
                    "hub.py",
                    "team",
                    "worker",
                    "--root",
                    str(self.root),
                    "--agent",
                    a,
                    "--adapter",
                    *self.adapter,
                ]
            )

        def stop(p):
            if p.poll() is None:
                p.terminate()
                p.wait(timeout=5)

        def wait_count(n):
            for _ in range(150):
                rows = self.op("chair", "wake_status")
                if len(rows) == n and all(r["state"] == "done" for r in rows):
                    return
                time.sleep(0.1)
            self.fail(str(rows))

        self.send("offline", "0")
        p = start("B")
        self.addCleanup(stop, p)
        wait_count(1)
        stop(p)
        self.send("resume", "1")
        for a in "BA":
            self.addCleanup(stop, start(a))
        wait_count(3)
        self.assertEqual(
            [r["tries"] for r in self.op("chair", "wake_status")], [1, 1, 1]
        )

    def test_default_budget_and_permanent(self):
        self.send(text="2")
        with patch("team.worker.subprocess.Popen", side_effect=OSError()):
            self.assertEqual(once(self.root, self.keys["B"], self.adapter), "failed")
        self.assertEqual(self.op("chair", "wake_status")[0]["state"], "uncertain")
        self.send("permanent")
        once(self.root, self.keys["B"], [sys.executable, "-c", "raise SystemExit(65)"])
        self.assertEqual(self.op("chair", "wake_status")[1]["state"], "blocked")
        self.assertEqual(self.op("B", action="claim"), {"state": "idle"})

    def test_auto_handoff(self):
        self.root = self.root.parent / "events"
        self.keys = init(
            self.root,
            wake_handoffs=True,
            **json.loads(Path("team/example.json").read_text(encoding="utf-8"))
        )
        self.op("B", "handoff", action="plan", batch="docs", sender="A", items=["one"])
        j = self.op("A", action="claim")
        self.assertTrue(j["name"].startswith("event."))
        self.assertEqual(json.loads(j["text"])["action"], "plan")
        self.op("A", action="finish", id=j["id"], token=j["token"])
        for _ in range(2):
            self.op(
                "A",
                "handoff",
                action="send",
                batch="docs",
                item="one",
                version=1,
                sha256="3" * 64,
            )
        self.assertEqual(len(self.op("B", "inbox")), 1)
        self.assertEqual(
            json.loads(self.op("B", action="claim")["text"])["status"], "sent"
        )
        with self.assertRaises(ValueError):
            self.send("event.1")
