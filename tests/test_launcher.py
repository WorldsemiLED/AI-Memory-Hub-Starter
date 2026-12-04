import json
import os
import shlex
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(os.name == "nt", "POSIX launcher fixture")
class LauncherTest(unittest.TestCase):
    def test_first_launch_two_separate_agent_configs_and_reinstall(self):
        started = time.monotonic()
        with tempfile.TemporaryDirectory(prefix="fictional-hub-") as directory:
            fixture = Path(directory)
            gh = fixture / "gh"
            gh.write_text("#!/bin/sh\nexec " + shlex.quote(sys.executable) + " "
                          + shlex.quote(str(ROOT / "tests/gh_fixture.py")) + ' "$@"\n')
            gh.chmod(0o755)
            env = dict(os.environ, PATH=str(fixture) + os.pathsep + os.environ["PATH"],
                       PYTHONPATH=str(ROOT), XDG_CONFIG_HOME=str(fixture / "first"),
                       HUB_FIXTURE_STATE=str(fixture / "repository.json"))

            def run(*args, environment=env, body=None):
                return subprocess.run(args, env=environment, check=True, capture_output=True,
                                      text=True, encoding="utf-8", input=body, timeout=25)

            installed = run(str(ROOT / "install.command"))
            self.assertIn("Ready / 已就绪", installed.stdout)
            setup_seconds = time.monotonic() - started
            runner = (sys.executable, str(ROOT / "hub.py"))
            second = dict(env, XDG_CONFIG_HOME=str(fixture / "second"))
            run(*runner, "--repo", "paper-otter/ai-memory", "connect", environment=second)
            run(*runner, "remember", "projects", "practice-kite", "--title", "Practice kite",
                "--source", "Comet", "--stdin", body="Use a green ribbon")
            state_before = json.loads(Path(env["HUB_FIXTURE_STATE"]).read_text())
            run(str(ROOT / "install.sh"))
            state_after = json.loads(Path(env["HUB_FIXTURE_STATE"]).read_text())
            self.assertTrue(state_after["private"])
            self.assertEqual(state_before["head"], state_after["head"])
            observed = json.loads(run(*runner, "read", "kite", environment=second).stdout)
            self.assertEqual(observed["entries"]["projects/practice-kite"]["body"], "Use a green ribbon")
            payload = (fixture / "first/ai-memory-hub/config.json").read_text()
            self.assertEqual(json.loads(payload), {"repo": "paper-otter/ai-memory"})
            print(f"Fixture: setup={setup_seconds:.2f}s, setup/second client/readback/reinstall="
                  f"{time.monotonic() - started:.2f}s")
