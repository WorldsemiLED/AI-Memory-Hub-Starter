import unittest, tempfile
from team.hub import init, call
from pathlib import Path
from team.manage import candidate


class Team(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name) / "team"
        self.keys = init(
            self.root,
            "fixture",
            {
                a: dict(permissions=["work", "verify"], skills={"qa": score})
                for a, score in zip("ABC", [9, 7, 5])
            },
            {"one": ("qa", []), "two": ("qa", [])},
            60,
            lead="A",
        )
        for a in "ABC":
            self.act(a, "heartbeat")
            self.act(a, "propose", text=a)
        for a in "ABC":
            self.act(
                a,
                "review",
                vote="A" if a != "A" else "B",
                comments={k: "check" for k in "ABC" if k != a},
            )
        self.act("chair", "tick")

    def act(self, a, op="view", **p):
        return call(self.root, self.keys[a], op, p)

    def test_transfer(self):
        self.act("A", "save", job="one", epoch=1, percent=40, text="saved")
        change = dict(revision=0, to="C", text="handoff", jobs={"one": 1})
        with self.assertRaises(ValueError):
            self.act("B", "transfer", **change)
        self.act("chair", "transfer", **change)
        with self.assertRaises(ValueError):
            self.act("chair", "transfer", **change)
        s = self.act("C")
        self.assertEqual(s["lead"], "C")
        self.assertEqual(s["jobs"]["one"]["checkpoint"]["text"], "saved")
        self.assertEqual(s["jobs"]["two"]["owner"], "B")
        with self.assertRaises(ValueError):
            self.act("A", "submit", job="one", epoch=1, text="stale")
        self.act("C", "submit", job="one", epoch=2, text="finished")
        self.act("A", "verify", job="one", epoch=2, accept=True, text="approved")
        self.assertEqual(self.act("C")["jobs"]["one"]["approved"], "A")

    def test_atomic(self):
        with self.assertRaises(ValueError):
            self.act(
                "chair",
                "transfer",
                revision=0,
                to="C",
                text="bad",
                jobs={"one": 1, "two": 1},
            )
        self.assertEqual(self.act("C")["jobs"]["one"]["owner"], "A")
        self.assertEqual(self.act("B")["lead"], "A")

    def test_delegation_and_feedback(self):
        self.act("A", "delegate", revision=0, job="two", epoch=1, to="C", text="switch")
        self.act("B", "flag", job="two", epoch=2, text="recheck")
        with self.assertRaises(ValueError):
            self.act("C", "submit", job="two", epoch=2, text="skip")
        self.act("C", "respond", job="two", epoch=2, issue=0, text="corrected")
        with self.assertRaises(ValueError):
            self.act("C", "resolve", job="two", epoch=2, issue=0, text="self")
        self.act("B", "resolve", job="two", epoch=2, issue=0, text="checked")
        self.act("C", "submit", job="two", epoch=2, text="ok")
        with self.assertRaises(ValueError):
            candidate(self.root)

    def test_wake(self):
        self.act("A", "invite", to="C", text="help", request_id="same")
        self.act("A", "invite", to="C", text="help", request_id="same")
        m = [m for m in self.act("C")["messages"] if m.get("request_id") == "same"]
        self.assertEqual(len(m), 1)
        self.assertNotIn(m[0], self.act("B")["messages"])
        with self.assertRaises(ValueError):
            self.act("A", "invite", to="C", text="changed", request_id="same")
