import json
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from team.hub import init, call, dump
from team.cards import once, digest
from team.board import render
from team.cli import snapshot


class Cards(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "team"
        self.keys = init(
            self.root,
            **json.loads(Path("team/example.json").read_text(encoding="utf-8"))
        )
        self.cmd = [sys.executable, "examples/card_demo.py"]

    def op(self, a, action, **p):
        return call(self.root, self.keys[a], "card", dict(action=action, **p))

    def send(self, n=1, text="red", a="A", to="B", version=1, name=None):
        return self.op(
            a,
            "send",
            to=to,
            name=name or "T" + str(n),
            seq=n,
            text=text,
            version=version,
        )

    def run_one(self, a="B"):
        return once(self.root, self.keys[a], self.cmd)

    def cursor(self):
        return self.op("A", "cursor", to="B")

    def test_sequence_gap_and_disconnect(self):
        self.send(2, "green")
        self.run_one()
        self.assertEqual(self.cursor(), 0)
        self.send()
        self.run_one()
        self.assertEqual(self.send()["stage"], "review")
        self.assertEqual(self.cursor(), 2)
        self.send(3, "blue")
        job = self.op("B", "claim")
        self.op("B", "save", id=job["id"], token=job["token"], result="4")
        self.assertEqual(self.cursor(), 2)
        self.assertEqual(self.send(2, "yellow"), {"stage": "conflict"})
        self.assertEqual(self.send(3, "blue")["stage"], "saved")
        with patch("team.cards.subprocess.run") as invoke:
            self.assertEqual(self.run_one(), "recovered")
            self.assertEqual(self.run_one(), "idle")
            invoke.assert_not_called()
        self.assertEqual(self.cursor(), 3)
        rows = self.op("B", "list")
        self.assertEqual(sorted(c["result"] for c in rows), ["3", "4", "5"])
        audit = call(self.root, self.keys["chair"], "audit")
        events = [e["data"]["event"] for e in audit if e["op"] == "card"]
        self.assertEqual(
            [events.count(k) for k in ("claim", "receipt", "conflict")], [3, 3, 1]
        )

    def test_reverse_and_visibility(self):
        self.send(text="secret-message")
        self.send(a="B", to="A")
        self.assertEqual(self.run_one("C"), "idle")
        self.assertEqual(self.op("C", "list"), [])
        self.assertNotIn("card_book", call(self.root, self.keys["C"], "view"))
        for a in "BA":
            self.assertEqual(self.run_one(a), "done")
        self.assertEqual(self.cursor(), 1)
        html = render(snapshot(self.root, self.keys["chair"]))
        self.assertIn("双向任务卡", html)
        self.assertNotIn("secret-message", html)

    def test_one_claim(self):
        self.send()
        with ThreadPoolExecutor(5) as pool:
            rows = list(pool.map(lambda _: self.op("B", "claim"), range(5)))
        self.assertEqual(sum("token" in row for row in rows), 1)
        self.assertNotIn("lease", self.op("B", "list")[0])

    def test_review_binds_result(self):
        card = self.send()
        self.run_one()
        info = dict(id=card["id"], proof=digest("3"), accept=False, reason="revise")
        for a in ("B", "C"):
            with self.assertRaises(ValueError):
                self.op(a, "review", **info)
        with self.assertRaises(ValueError):
            self.op("A", "review", **dict(info, proof=digest("2")))
        with self.assertRaises(ValueError):
            self.send(2, version=2, name="T1")
        self.op("A", "review", **info)
        self.send(2, version=2, name="T1")
        self.run_one()
        row = self.send(2, version=2, name="T1")
        self.assertEqual(
            self.op(
                "A", "review", **dict(info, id=row["id"], accept=True, reason="checked")
            )["stage"],
            "accepted",
        )
        with self.assertRaises(ValueError):
            self.op("A", "review", **info)

    def test_uncertain_never_auto_reexecutes(self):
        self.send()
        job = self.op("B", "claim")
        with patch("team.hub.time.time", return_value=time.time() + 121):
            self.assertEqual(self.run_one(), "idle")
            self.assertEqual(self.op("A", "list")[0]["stage"], "uncertain")
            with self.assertRaises(ValueError):
                self.op("B", "save", id=job["id"], token=job["token"], result="3")
            data = dict(
                id=job["id"],
                attempt=1,
                decision="confirmed",
                result="3",
                proof=digest("3"),
                evidence="output verified",
            )
            with self.assertRaises(ValueError):
                self.op("A", "recover", **data)
            self.op("chair", "recover", **data)
            self.assertEqual(self.cursor(), 1)
        self.assertEqual(self.run_one(), "idle")

    def test_stale_token_after_retry(self):
        self.send()
        job = self.op("B", "claim")
        with patch("team.hub.time.time", return_value=time.time() + 121):
            self.op(
                "chair",
                "recover",
                id=job["id"],
                attempt=1,
                decision="not_run",
                evidence="worker never started",
            )
        self.op("B", "claim")
        with self.assertRaises(ValueError):
            self.op("B", "save", id=job["id"], token=job["token"], result="late")

    def test_revision(self):
        def pub(n, t):
            return self.op(
                "A",
                "publish",
                to="B",
                revision=n,
                text=t,
                name="release",
                source="test",
            )

        self.assertEqual(
            [pub(2, "yes"), pub(1, "no"), pub(2, "yes"), pub(2, "no")],
            ["current", "historical", "duplicate", "conflict"],
        )
        f = self.op("B", "facts")[0]
        self.assertEqual(f["revision"], 2)
        self.assertEqual(f["history"]["2"]["text"], "yes")
        self.assertEqual(len(f["history"]), 2)
        self.assertEqual(self.op("C", "facts"), [])

    def test_invalid(self):
        for n in (True, 0, -1, 1.2):
            with self.assertRaises(ValueError):
                self.send(n)
        self.send()
        self.assertEqual(self.send(name="another")["stage"], "conflict")
        with self.assertRaises(ValueError):
            self.send(to="A")

    def test_review_worker(self):
        self.send()
        self.assertEqual(self.run_one(), "done")
        self.assertEqual(
            once(
                self.root,
                self.keys["A"],
                [sys.executable, "examples/card_review.py"],
                review=True,
            ),
            "reviewed",
        )
        self.assertEqual(self.send()["stage"], "accepted")
        self.assertEqual(self.op("A", "claim_review"), {"state": "idle"})

    def test_rate_limit(self):
        for n in range(1, 8):
            self.send(n)
        for _ in range(6):
            self.assertIn("token", self.op("B", "claim"))
        self.assertEqual(self.op("B", "claim"), {"state": "limited"})

    def test_concurrent_review(self):
        self.send()
        self.run_one()
        job = self.op("A", "claim_review")
        self.assertEqual(self.op("A", "claim_review"), {"state": "idle"})
        with patch("team.hub.time.time", return_value=time.time() + 121):
            with self.assertRaises(ValueError):
                self.op(
                    "A",
                    "review",
                    id=job["id"],
                    token=job["token"],
                    proof=job["proof"],
                    accept=True,
                    reason="late",
                )

    def test_unknown_adapter_output(self):
        self.send()
        with self.assertRaises(ValueError):
            once(self.root, self.keys["B"], [sys.executable, "-c", 'print("{}")'])
        self.assertEqual(self.cursor(), 0)
        with patch("team.hub.time.time", return_value=time.time() + 130):
            row = self.op("A", "list")[0]
            self.assertEqual(row["stage"], "uncertain")
            with self.assertRaises(ValueError):
                self.op(
                    "chair",
                    "recover",
                    id=row["id"],
                    attempt=2,
                    decision="not_run",
                    evidence="stale",
                )
            self.assertEqual(self.run_one(), "idle")

    def test_bad_receipt(self):
        self.send()
        job = self.op("B", "claim")
        saved = self.op("B", "save", id=job["id"], token=job["token"], result="3")
        for a, proof in (("A", saved["proof"]), ("B", digest("4"))):
            with self.assertRaises(ValueError):
                self.op(a, "ack", id=job["id"], proof=proof)
        self.assertEqual(self.cursor(), 0)
        for _ in range(2):
            self.op("B", "ack", id=job["id"], proof=saved["proof"])
        self.assertEqual(self.cursor(), 1)
