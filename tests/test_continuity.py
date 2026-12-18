"""V3 functional and compatibility checks."""

import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

from team.hub import init, call, dump
from team.cards import once
from team.continuity import demo, pack, link_versions
from team.cli import snapshot
from team.board import render


class Continuity(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "test"
        self.keys = init(
            self.root,
            **json.loads(Path("team/example.json").read_text(encoding="utf-8"))
        )
        self.ctx = dict(
            memory="private fact",
            skills="inspect",
            materials="doc",
            decisions="yes",
            progress="1",
            next="2",
            criteria="proof",
        )
        self.data = dict(
            to="B",
            name="project",
            version=1,
            seq=1,
            text="private work",
            backup="C",
            brief=self.ctx,
            replay_safe=True,
        )

    def op(self, a, action, **p):
        return call(self.root, self.keys[a], "card", dict(action=action, **p))

    def later(self):
        return patch("team.hub.time.time", return_value=time.time() + 125)

    def test_unclaimed(self):
        self.op("A", "send", **self.data)
        self.assertEqual(self.op("C", "list"), [])
        with self.later():
            self.assertEqual(self.op("B", "claim"), {"state": "idle"})
            self.assertEqual(self.op("C", "claim")["executor"], "C")

    def test_fence_and_access(self):
        c = self.op("A", "send", **self.data)
        j = self.op("B", "claim")
        old = dict(id=c["id"], token=j["token"])
        self.op("B", "checkpoint", **old, context=dict(self.ctx, progress="2"))
        self.assertEqual(self.op("C", "claim")["state"], "idle")
        with self.assertRaises(ValueError):
            self.op("C", "pack", id=c["id"])
        with self.later():
            with ThreadPoolExecutor(3) as pool:
                claims = list(pool.map(lambda _: self.op("C", "claim"), range(3)))
            jobs = [j for j in claims if "token" in j]
            self.assertEqual(len(jobs), 1)
            new = dict(id=c["id"], token=jobs[0]["token"])
            self.assertEqual(self.op("B", "list"), [])
            with self.assertRaises(ValueError):
                self.op("B", "save", **old, result="late")
            with self.assertRaises(ValueError):
                self.op("C", "save", **new, result="no summary")
            with self.assertRaises(ValueError):
                self.op("C", "resume", **new, checksum="bad", summary="2")
            bundle = self.op("C", "pack", id=c["id"])
            self.assertEqual(
                bundle["package"]["history"][-1]["context"]["progress"], "2"
            )
            self.assertNotIn("token", dump(bundle))
            self.op("C", "resume", **new, checksum=bundle["checksum"], summary="read")
            result = self.op("C", "save", **new, result="final")
            self.op("C", "ack", id=c["id"], proof=result["proof"])
            self.assertEqual(self.op("A", "cursor", to="B"), 1)
            self.assertNotIn(
                "private fact", render(snapshot(self.root, self.keys["chair"]))
            )

    def test_no_implicit_grant(self):
        for bad in [
            dict(replay_safe=False),
            dict(backup="A"),
            dict(brief={}),
            dict(backup="Z"),
        ]:
            with self.assertRaises(ValueError):
                self.op("A", "send", **dict(self.data, **bad))

    def test_reject_tampering(self):
        c = self.op("A", "send", **self.data)
        c["checkpoints"][0]["context"]["next"] = "wrong"
        with self.assertRaises(ValueError):
            pack(c)

    def test_daily_and_version(self):
        c = self.op("A", "send", **self.data)
        for version in [1, 2]:
            if version == 2:
                c = self.op("A", "send", **dict(self.data, version=2, seq=2))
                self.assertEqual(len(self.op("A", "board")["rows"]), 1)
            j = self.op("B", "claim")
            saved = self.op("B", "save", id=c["id"], token=j["token"], result="ok")
            proof = dict(id=c["id"], proof=saved["proof"])
            self.assertEqual(self.op("B", "ack", **proof)["delivery"], "pending")
            with self.assertRaises(ValueError):
                self.op("B", "seen", **proof, summary="not reviewer")
            self.assertEqual(
                self.op("A", "seen", **proof, summary="ok")["delivery"], "confirmed"
            )
            self.op("A", "review", **proof, accept=version == 2, reason="checked")
        rows = self.op("A", "list")
        self.assertTrue(all(not c["waiting"] for c in rows))
        old = next(c for c in rows if c["version"] == 1)
        old.pop("superseded")
        link_versions({c["id"]: c for c in rows})
        self.assertIn("superseded", old)
        self.assertEqual(
            call(self.root, self.keys["A"], "daily")["card_counts"],
            dict(accepted=1, returned=1),
        )
        self.assertEqual(
            call(self.root, self.keys["C"], "daily")["card_counts"],
            dict(accepted=0, returned=0),
        )

    def test_team(self):
        p = dict(
            name="pitch",
            text="Check",
            members={
                "B": dict(role="proposal", seq=1),
                "C": dict(role="critic", seq=1),
            },
        )
        self.op("A", "team", **p)
        self.op("A", "team", **p)
        self.assertEqual(len(self.op("A", "list")), 2)
        self.assertNotIn("critic", dump(self.op("B", "list")))
        self.assertIn("critic", self.op("C", "claim")["text"])

    def test_atomic_team(self):
        with self.assertRaises(ValueError):
            self.op(
                "A",
                "team",
                name="test",
                text="job",
                members={"B": dict(role="one", seq=1), "Z": dict(role="two", seq=1)},
            )
        self.assertEqual(self.op("B", "list"), [])

    def test_worker(self):
        self.op("A", "send", **self.data)
        self.op("B", "claim")
        with self.later():
            code = """import sys,json
j=json.load(sys.stdin)
print(json.dumps(dict(id=j['id'],checksum=j['handover']['checksum'],summary='step 2',result='done')))"""
            self.assertEqual(
                once(self.root, self.keys["C"], [sys.executable, "-c", code]), "done"
            )

    def test_demo(self):
        self.assertEqual(demo()["board"]["counts"]["accepted"], 1)

    def test_planned_switch(self):
        c = self.op("A", "send", **self.data)
        job = self.op("B", "claim")
        ref = dict(id=c["id"], token=job["token"])
        self.assertEqual(
            self.op("B", "handover", **ref, context=self.ctx)["stage"], "takeover"
        )
        with self.assertRaises(ValueError):
            self.op("B", "save", **ref, result="late")
        self.assertEqual(self.op("C", "claim")["executor"], "C")

    def test_renewal(self):
        self.op("A", "send", **self.data)
        job = self.op("B", "claim")
        with patch("team.hub.time.time", return_value=time.time() + 70):
            self.op("B", "renew", id=job["id"], token=job["token"])
        with self.later():
            self.assertEqual(self.op("C", "claim")["state"], "idle")

    def test_handover_note(self):
        c = self.op("A", "send", **self.data)
        job = self.op("B", "claim")
        note = self.op("A", "note", id=c["id"])
        self.assertIn("private fact", note)
        self.assertNotIn(job["token"], note)
        self.assertIn("验收标准", note)
        with self.assertRaises(ValueError):
            self.op("C", "note", id=c["id"])

    def test_bridge_renew_before_resume(self):
        self.op("A", "send", **self.data)
        self.op("B", "claim")
        with self.later():
            j = self.op("C", "claim")
        ref = dict(id=j["id"], token=j["token"])
        for t in (80, 160, 240, 320, 400, 480, 560):
            with patch("team.hub.time.time", return_value=j["claimed"] + t):
                until = self.op("C", "renew", **ref)
                self.assertLessEqual(until, j["claimed"] + 600)
                with self.assertRaises(ValueError):
                    self.op("C", "save", **ref, result="no readback")
        with patch("team.hub.time.time", return_value=j["claimed"] + 601):
            with self.assertRaises(ValueError):
                self.op("C", "renew", **ref)
