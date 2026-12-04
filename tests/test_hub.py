import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from hub import HubError, GitHub, Repository, run_cli
from tests.fake_github import FakeGitHub


class MemoryTest(unittest.TestCase):
    def setUp(self):
        self.server = FakeGitHub()
        self.repository = Repository(GitHub(self.server), "paper-otter/ai-memory")
        self.repository.setup("ChatGPT")

    def save(self, body, source="Comet", category="preferences", key="report"):
        return self.repository.edit(lambda memory: memory.remember(
            category, key, "Weekly report", body, source
        ))

    def test_separate_agents_sync_dedup_and_conflict(self):
        other = Repository(GitHub(self.server), "paper-otter/ai-memory")
        self.assertEqual(self.save("Use green labels"), "saved")
        before = self.server.head
        self.assertEqual(self.save("  Use  green labels ", "Moon"), "duplicate")
        self.assertEqual(before, self.server.head)
        self.assertEqual(other.read().data["entries"]["preferences/report"]["body"], "Use green labels")
        result = other.edit(lambda m: m.remember(
            "preferences", "report", "Weekly report", "Use blue labels", "Moon"
        ))
        self.assertTrue(result.startswith("pending "))
        proposal = result.split()[1]
        self.assertEqual(self.repository.read().data["entries"]["preferences/report"]["revision"], 1)
        self.assertEqual(self.repository.edit(lambda m: m.review(proposal, True)), "accepted")
        self.assertEqual(other.read().data["entries"]["preferences/report"]["revision"], 2)

    def test_retry_setup_preserves_records_and_maintainer(self):
        self.save("Green")
        before = self.server.head
        self.repository.setup("Other AI")
        self.assertEqual(before, self.server.head)
        self.assertEqual(self.repository.read().data["maintainer"], "ChatGPT")

    def test_changed_head_retries_without_losing_either_write(self):
        self.server.race = lambda: self.save("Bring a paper map", category="projects", key="outing")
        self.save("Green")
        self.assertEqual(set(self.repository.read().data["entries"]), {"preferences/report", "projects/outing"})

    def test_public_and_unrelated_repositories_are_refused(self):
        self.server.private = False
        with self.assertRaises(HubError):
            self.save("Green")
        self.server.private = True
        stranger = FakeGitHub()
        stranger.create()
        stranger.files["README.md"] = "Unrelated files"
        repo = Repository(GitHub(stranger), "paper-otter/ai-memory")
        with self.assertRaises(HubError):
            repo.setup("ChatGPT")
        self.assertEqual(stranger.head, "initial")

    def test_access_and_network_failures_preserve_head(self):
        for status in (403, 0, 503):
            with self.subTest(status=status):
                before = self.server.head
                self.server.failure = status
                with self.assertRaises(HubError):
                    self.save("Green")
                self.assertEqual(before, self.server.head)

    def test_sensitive_and_invalid_input_rejected_before_write(self):
        before = self.server.head
        text = "ghp_" + "a" * 36
        with self.assertRaises(HubError):
            self.save(text)
        with self.assertRaises(HubError):
            self.save("Green", key="../../escape")
        self.assertEqual(before, self.server.head)

    def test_stale_candidate_can_be_rejected_but_cannot_overwrite(self):
        self.save("Green")
        first = self.save("Blue").split()[1]
        second = self.save("Violet").split()[1]
        self.repository.edit(lambda m: m.review(first, True))
        before = self.server.head
        with self.assertRaises(HubError):
            self.repository.edit(lambda m: m.review(second, True))
        self.assertEqual(before, self.server.head)
        self.repository.edit(lambda m: m.review(second, False))
        self.assertEqual(self.repository.read().data["entries"]["preferences/report"]["body"], "Blue")

    def test_maintenance_repairs_index_and_then_is_noop(self):
        self.save("Green")
        self.server.files["INDEX.md"] = "stale"
        self.repository.edit(lambda m: "maintained")
        self.assertIn("preferences/report", self.server.files["INDEX.md"])
        before = self.server.head
        self.repository.edit(lambda m: "maintained")
        self.assertEqual(before, self.server.head)

    def test_periodic_maintenance_repeats_and_stops_cleanly(self):
        self.server.files["INDEX.md"] = "stale"
        with patch("hub.time.sleep", side_effect=[None, KeyboardInterrupt]) as sleep:
            self.assertEqual(run_cli(["--repo", "paper-otter/ai-memory", "watch", "--minutes", "1"],
                                     self.server), 0)
        self.assertEqual(sleep.call_count, 2)
        self.assertIn("Confirmed", self.server.files["INDEX.md"])

    def test_initialization_recovers_after_create_without_replacing_other_files(self):
        server = FakeGitHub()
        server.create()
        server.files["README.md"] += "\n" + server.description
        repo = Repository(GitHub(server), "paper-otter/ai-memory")
        repo.setup("Comet")
        self.assertEqual(repo.read().data["maintainer"], "Comet")

    def test_cli_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            pointer = Path(directory) / "config.json"
            self.assertEqual(run_cli(["--config", str(pointer), "setup"], self.server), 0)
            self.assertEqual(run_cli([
                "--config", str(pointer), "remember", "projects", "kite",
                "--title", "Paper kite", "--body", "Use a green ribbon", "--source", "Comet",
            ], self.server), 0)
            self.assertEqual(run_cli(["--config", str(pointer), "read", "kite"], self.server), 0)
            self.assertNotIn("green ribbon", pointer.read_text())


if __name__ == "__main__":
    unittest.main()
