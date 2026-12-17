import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest


class OfflineTeam(unittest.TestCase):
    def test_clients_and_watcher(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "team"
            exe = [sys.executable, "hub.py", "team"]

            def command(op, *args, data=None):
                argv = [*exe, op, "--root", str(root), *args]
                if data is not None:
                    argv.append("--stdin")
                return json.loads(
                    subprocess.check_output(
                        argv, input=json.dumps(data), text=True, encoding="utf8"
                    )
                )

            def agent(name, op, data=None):
                return command("act", "--agent", name, "--op", op, data=data)

            command("init")
            request = dict(
                id="check",
                topic="sample",
                text="Check the count",
                status="help",
                to="B",
            )
            agent("A", "journal", request)
            agent("A", "journal", request)
            inbox = agent("B", "inbox")
            self.assertEqual([x["body"] for x in inbox], [request])
            agent(
                "B",
                "journal",
                dict(id="answer", topic="sample", text="Checked", status="reported"),
            )
            agent("B", "ack", {"id": inbox[0]["id"]})
            self.assertEqual(agent("B", "inbox"), [])
            self.assertEqual(agent("A", "daily")["entries"][1]["text"], "Checked")
            process = subprocess.Popen([*exe, "watch", "--root", str(root)])
            try:
                for _ in range(100):
                    if (root / "board.html").exists():
                        break
                    time.sleep(0.05)
                self.assertIn(
                    "Checked", (root / "board.html").read_text(encoding="utf8")
                )
                self.assertEqual(
                    json.loads(
                        next(root.glob("daily-*.json")).read_text(encoding="utf8")
                    )["missing"],
                    ["C"],
                )
            finally:
                process.terminate()
                process.wait(timeout=5)
