import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from deployer import github, sync
from deployer.clash import Clash, DNS, MERGE, adapt_dns
from deployer.storage import history, lock

ROOT = Path(__file__).resolve().parents[1]
SHA = "a" * 40


class DeploymentTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.sr = self.root / "icloud"
        self.sr.mkdir()
        self.cl = self.root / "clash"
        (self.cl / "profiles").mkdir(parents=True)
        self.cfg = {"shadowrocket": self.sr, "clash": self.cl, "app": self.root,
                    "repository": "owner/project", "keep": 2}
        self.path = self.sr / "SR-v4.conf"
        self.source = {name: (ROOT / name).read_bytes() for name in github.FILES["shadowrocket"]}
        self.path.write_bytes(next(iter(self.source.values())))
        shutil.copy(ROOT / "clash/merge.yaml", self.cl / "profiles" / MERGE)
        shutil.copy(ROOT / "clash/dns_config.yaml", self.cl / DNS)
        sync.baseline(self.root, self.cfg, ROOT)
        self.fetch = patch.object(github, "fetch", return_value={"sha": SHA}).start()
        self.download = patch.object(github, "download", return_value=self.source).start()
        self.addCleanup(patch.stopall)

    def deploy(self, sha=SHA, **kwargs):
        self.fetch.return_value = {"sha": sha}
        return sync.deploy(self.root, self.cfg, "shadowrocket", sha, **kwargs)

    def change(self, label):
        self.download.return_value = {k: v + b"\n# " + label.encode() for k, v in self.source.items()}

    def test_initial_guard_and_noop(self):
        self.change("previous")
        self.assertIn("waiting", self.deploy())
        self.download.return_value = self.source
        self.assertEqual(self.deploy(), "unchanged")
        self.assertEqual(self.deploy("b" * 40), "unchanged")
        self.assertEqual(list(self.sr.iterdir()), [self.path])

    def test_drift(self):
        self.deploy()
        self.path.write_text("user change")
        with self.assertRaisesRegex(RuntimeError, "local changes"):
            self.deploy("b" * 40)
        self.assertEqual(self.path.read_text(), "user change")

    def test_version_rollback_and_pause(self):
        self.deploy()
        self.change("v5")
        other = "b" * 40
        self.assertEqual(self.deploy(other, dry=True), "would update")
        self.assertFalse((self.sr / "SR-v5.conf").exists())
        self.assertIn("SR-v5.conf", self.deploy(other))
        self.assertIn("SR-v6.conf", self.deploy(rollback=True))
        self.assertEqual((self.sr / "SR-v6.conf").read_bytes(), self.path.read_bytes())
        self.assertIn("paused", self.deploy(other))
        self.assertIn("SR-v7.conf", self.deploy(other, resume=True))
        self.assertEqual(len(history(self.root, "shadowrocket")), 2)

    def test_database_never_replaced(self):
        self.deploy()
        (self.sr / "SR-v5.db").write_bytes(b"db")
        self.change("next")
        with self.assertRaises(RuntimeError):
            self.deploy("b" * 40)
        self.assertEqual((self.sr / "SR-v5.db").read_bytes(), b"db")

    def test_dns_preserves_native_keys(self):
        current = {"hosts": {"local": "127.0.0.1"}, "dns": {"fake-ip-range6": "keep",
                   "fallback-filter": {"geoip-code": "CN"}}}
        result = adapt_dns(current, {"dns": {"fallback-filter": {"geoip": False}, "hosts": {}}})
        self.assertEqual(result["hosts"], current["hosts"])
        self.assertEqual(result["dns"]["fake-ip-range6"], "keep")
        self.assertEqual(result["dns"]["fallback-filter"], {"geoip": False, "geoip-code": "CN"})

    def test_clash_recovery(self):
        client = Clash(self.cfg)
        before = client.current()
        desired = {**before, MERGE: before[MERGE] + b"\n# new"}
        with patch.object(client, "validate"), patch("deployer.clash.running", return_value=True), \
                patch("deployer.clash.quit_app"), patch("deployer.clash.api", side_effect=[
                    {"tun": {"enable": True}, "mode": "rule"}, {"proxies": {}}]), \
                patch.object(client, "start_verify", side_effect=[RuntimeError("reload"), None]) as start:
            with self.assertRaisesRegex(RuntimeError, "reload"):
                client.apply(desired, before)
            self.assertEqual(start.call_count, 2)
            self.assertEqual(client.current(), before)

    def test_moved_branch(self):
        self.deploy()
        self.change("next")
        self.fetch.return_value = {"sha": "c" * 40}
        with self.assertRaisesRegex(RuntimeError, "main moved"):
            sync.deploy(self.root, self.cfg, "shadowrocket", "b" * 40)
        self.assertEqual(list(self.sr.iterdir()), [self.path])

    def test_lock(self):
        with lock(self.root):
            with self.assertRaises(BlockingIOError), lock(self.root):
                pass

    def test_ci_gate(self):
        good = dict(head_sha=SHA, head_branch="main", event="push", status="completed", conclusion="success")
        for change in ({"conclusion": "failure"}, {"head_sha": "other"}, {"event": "pull_request"}):
            self.fetch.side_effect = [{"sha": SHA}, {"workflow_runs": [{**good, **change}]}]
            with self.assertRaises(RuntimeError):
                github.approved("owner/project")
        self.fetch.side_effect = [{"sha": SHA}, {"workflow_runs": []}]
        self.assertIsNone(github.approved("owner/project"))

    def test_rejected_release_blocked_until_retry_or_new_sha(self):
        from deployer.clash import RejectedRelease
        from deployer.storage import load

        src = {k: (ROOT / k).read_bytes() for k in github.FILES["clash"]}
        self.download.return_value = src
        sync.deploy(self.root, self.cfg, "clash", SHA)
        src["clash/merge.yaml"] += b"\n# change"
        bad = "b" * 40
        self.fetch.return_value = {"sha": bad}
        with patch.object(Clash, "apply", side_effect=RejectedRelease("rolled back")) as apply:
            with self.assertRaises(RejectedRelease):
                sync.deploy(self.root, self.cfg, "clash", bad)
            self.assertIn("blocked", sync.deploy(self.root, self.cfg, "clash", bad))
            self.assertEqual(apply.call_count, 1)
            with self.assertRaises(RejectedRelease):
                sync.deploy(self.root, self.cfg, "clash", bad, resume=True)
            self.assertEqual(load(self.root / "state.json")["clash"]["failure_count"], 2)
            self.fetch.return_value = {"sha": "c" * 40}
            with self.assertRaises(RejectedRelease):
                sync.deploy(self.root, self.cfg, "clash", "c" * 40)
            self.assertEqual(apply.call_count, 3)

    def test_unchanged_head_still_checks_drift(self):
        self.deploy()
        self.fetch.reset_mock()
        with patch.object(sync, "settings", return_value=self.cfg):
            self.assertEqual(sync.sync(self.root, ["shadowrocket"]), ["shadowrocket: unchanged"])
            self.fetch.assert_called_once_with("owner/project", "commits/main")
            self.path.write_text("changed")
            with self.assertRaisesRegex(RuntimeError, "local changes"):
                sync.sync(self.root, ["shadowrocket"])

    def test_dns_three_way(self):
        from deployer.clash import managed_dns
        old = managed_dns({"dns": {"port": 53, "hosts": {"old": "a"}, "nested": {"remove": 1}}})
        local = {"dns": {"port": 54, "nested": {"remove": 1, "native": True}},
                 "hosts": {"local": "ok", "old": "a"}}
        new = {"dns": {"port": 53, "hosts": {}, "nested": {"added": 2}}}
        self.assertEqual(adapt_dns(local, new, old),
                         {"dns": {"port": 54, "nested": {"native": True, "added": 2}},
                          "hosts": {"local": "ok"}})
        new["dns"]["port"] = 55
        with self.assertRaisesRegex(RuntimeError, "DNS conflict"):
            adapt_dns(local, new, old)

    def test_v1_dns_migration_checks_hash(self):
        from deployer.storage import digest
        key = "clash/dns_config.yaml"
        old = {"source": {key: digest(b"dns: {}")}, "sha": SHA}
        self.fetch.return_value = b"dns: {}"
        self.assertEqual(sync.previous_dns("o/r", old, {key: b"new"}), {"dns": {}, "hosts": {}})
        self.fetch.return_value = b"wrong"
        with self.assertRaisesRegex(RuntimeError, "baseline"):
            sync.previous_dns("o/r", old, {key: b"new"})

    def test_exclusive_publish(self):
        from deployer.shadowrocket import publish_exclusive
        temp = self.sr / "stage"
        temp.write_text("new")
        before = self.path.read_bytes()
        with self.assertRaises(FileExistsError):
            publish_exclusive(temp, self.path)
        self.assertEqual(self.path.read_bytes(), before)
