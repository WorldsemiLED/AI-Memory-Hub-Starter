import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from team.cli import demo, publish
from team.hub import call, init


class Journal(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "project"
        self.spec = json.loads(Path("team/example.json").read_text(encoding="utf8"))
        self.keys = init(self.root, **self.spec)
        self.data = dict(id="req", topic="pack", status="help", to="B", text="count")

    def act(self, a, op, **data):
        return call(self.root, self.keys[a], op, data)

    def test_retry(self):
        with ThreadPoolExecutor(4) as pool:
            results = list(
                pool.map(lambda _: self.act("A", "journal", **self.data), range(8))
            )
        self.assertTrue(all(results))
        self.assertEqual(len(self.act("B", "inbox")), 1)
        self.assertEqual(self.act("C", "inbox"), [])
        self.act("B", "ack", id=0)
        self.act("A", "journal", **self.data)
        self.assertEqual(self.act("B", "inbox"), [])
        with self.assertRaises(ValueError):
            self.act("A", "journal", **dict(self.data, text="conflict"))
        self.assertEqual(len(self.act("C", "daily")["entries"]), 1)

    def test_carry_and_status(self):
        self.act("A", "journal", **self.data)
        tomorrow = str(date.today() + timedelta(days=1))
        future = self.act("B", "daily", day=tomorrow)
        self.assertEqual(len(future["follow_up"]), 1)
        self.assertEqual(future["entries"], [])
        self.act(
            "A", "journal", id="next", topic="pack", status="reported", text="done"
        )
        report = publish(self.root, self.keys["chair"], "")
        self.assertEqual(report["verified"], [])
        self.assertEqual(report["follow_up"], [])
        self.assertEqual(report["missing"], ["B", "C"])
        self.assertEqual(
            json.loads(next(self.root.glob("daily-*.json")).read_text()), report
        )

    def test_visibility(self):
        self.act("A", "propose", text="private")
        self.act("A", "journal", **self.data)
        self.assertNotIn("private", str(self.act("B", "daily")))
        for bad in [
            dict(status="verified"),
            dict(actor="B"),
            dict(to="A"),
            dict(text=""),
        ]:
            with self.assertRaises(ValueError):
                self.act("A", "journal", **dict(self.data, **bad))
        with self.assertRaises(ValueError):
            call(self.root, "invalid", "daily")
        with self.assertRaises(FileExistsError):
            init(self.root, **self.spec)

    def test_board(self):
        from team.cli import snapshot, render

        self.act("A", "journal", **dict(self.data, text="<script>bad()</script>"))
        html = render(snapshot(self.root, self.keys["chair"]))
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn(self.keys["A"], html)

    def test_two_roles(self):
        result = demo()
        self.assertEqual(result["phase"], "done")
        item = result["daily"]["verified"][0]
        self.assertNotEqual(item["author"], item["reviewer"])
