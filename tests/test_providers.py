from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from deployer import providers, sync
from deployer.storage import save

ROOT = Path(__file__).resolve().parents[1]
SHA = "a" * 40


class ProviderTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cfg = {"repository": "youleiy/netprism", "clash": self.root, "app": self.root}
        (self.root / "ruleset").mkdir()
        (self.root / "clash-verge.yaml").write_bytes((ROOT / "clash/merge.yaml").read_bytes())
        self.cache = self.root / "ruleset/business.list"
        self.data = b"# example\nDOMAIN-SUFFIX,example.com\n"
        for name in providers.LISTS:
            (self.root / f"ruleset/{name}.list").write_bytes(self.data)
        self.active = {name: {"ruleCount": 1} for name in providers.LISTS}
        self.writes = []

        def api(runtime, path, body=None):
            if body is None:
                return {"providers": self.active}
            self.writes.append(path)

        self.addCleanup(patch.stopall)
        patch.object(providers, "api", side_effect=api).start()
        self.head = patch.object(providers.github, "head", return_value=SHA).start()
        self.fetch = patch.object(providers.github, "fetch", return_value=self.data).start()
        self.curl = patch.object(providers.subprocess, "run").start()
        self.curl.return_value.stdout = self.data

    def check(self, dry=False):
        return providers.reconcile(self.root, self.cfg, SHA, dry)

    def test_same_count_new_content_and_no_repeat(self):
        self.cache.write_bytes(b"DOMAIN-SUFFIX,old.com\n")
        self.assertIn("business: would refresh 1/1", self.check(True))
        self.assertFalse((self.root / "provider-baseline.json").exists())
        self.assertFalse(self.writes)
        self.assertIn("business: updated 1/1", self.check())
        self.assertEqual(self.cache.read_bytes(), self.data)
        self.fetch.reset_mock()
        self.assertIn("business: verified 1/1", self.check())
        self.fetch.assert_not_called()
        self.assertEqual(self.writes, ["/providers/rules/business"])

    def test_count_mismatch_retries(self):
        self.active["business"]["ruleCount"] = 0
        with self.assertRaisesRegex(RuntimeError, "loaded 0/1"):
            self.check()
        self.active["business"]["ruleCount"] = 1
        self.assertIn("business: verified 1/1", self.check())

    def test_stale_raw_or_moving_main(self):
        self.cache.write_bytes(b"old")
        self.curl.return_value.stdout = b"stale"
        with self.assertRaisesRegex(RuntimeError, "Raw"):
            self.check()
        self.curl.return_value.stdout = self.data
        self.head.return_value = "b" * 40
        with self.assertRaisesRegex(RuntimeError, "main"):
            self.check()
        self.assertFalse(self.writes)
        self.assertEqual(self.cache.read_bytes(), b"old")

    def test_offline_and_unmanaged_profile(self):
        with patch.object(providers, "api", side_effect=ConnectionRefusedError):
            self.assertEqual(self.check(), ["providers: waiting for Mihomo"])
        (self.root / "clash-verge.yaml").write_text("rule-providers: {}")
        with self.assertRaisesRegex(RuntimeError, "unexpected active provider"):
            self.check()
        self.assertFalse(self.writes)

    def test_concurrent_cache_change(self):
        self.cache.write_bytes(b"old")
        def api(runtime, path, body=None):
            if body is not None:
                self.cache.write_bytes(b"newer")
            return {"providers": self.active}

        with patch.object(providers, "api", side_effect=api):
            with self.assertRaisesRegex(RuntimeError, "cache or main changed"):
                self.check()
        self.assertEqual(self.cache.read_bytes(), b"newer")

    def test_new_commit_same_profile(self):
        save(self.root / "state.json", {"clash": {"sha": "b" * 40}})
        self.cache.write_bytes(b"old")
        with patch.object(sync, "settings", return_value=self.cfg), \
                patch.object(sync, "deploy", return_value="unchanged"), \
                patch.object(sync.github, "approved", return_value=None) as approved:
            self.assertEqual(sync.sync(self.root, ["clash"]), ["waiting for main CI"])
            self.assertFalse(self.writes)
            approved.return_value = SHA
            self.assertIn("business: updated 1/1", sync.sync(self.root, ["clash"]))
            self.assertEqual(self.writes, ["/providers/rules/business"])
