from concurrent.futures import Future
from datetime import datetime
import json
from pathlib import Path
from subprocess import CompletedProcess
import tempfile
import unittest
from unittest.mock import patch

from builder import config, shadowrocket
from builder.validation import validate_graph
from deployer import agent, storage
from rule_health import check_ai_coverage, check_domains, fetch, parse_list


class Checks(unittest.TestCase):
    @patch("rule_health.time.sleep")
    @patch("rule_health.subprocess.run")
    def test_retry_discards_partial_download(self, run, sleep):
        run.side_effect = [CompletedProcess([], 56, b"partial", b"reset"),
                           CompletedProcess([], 0, b"complete", b"")]
        self.assertEqual(fetch("https://cdn.jsdelivr.net/test.list"), "complete")
        sleep.assert_called_once_with(2)

    @patch("rule_health.time.sleep")
    @patch("rule_health.subprocess.run")
    def test_persistent_http_error(self, run, sleep):
        run.return_value = CompletedProcess([], 22, b"", b"HTTP 403")
        with self.assertRaisesRegex(RuntimeError, "HTTP 403"):
            fetch("https://cdn.jsdelivr.net/test.list")
        self.assertEqual(run.call_count, 3)

    def test_group_graph(self):
        for graph in [{"a": ["a"]}, {"a": ["b"], "b": ["a"]}]:
            with self.assertRaisesRegex(ValueError, "Cyclic"):
                validate_graph(graph, set())
        for group in ("A = select", "A = select,policy-regex-filter=(",
                      "A = select,B\nB = select,A"):
            with self.subTest(group=group), self.assertRaises(ValueError):
                shadowrocket.validate_profile(
                    f"[Proxy Group]\n{group}\n[Rule]\nRULE-SET,https://example.org/r,A\nFINAL,A",
                    Path("sample"))

    def test_expected_final(self):
        shared = config.load_shared()
        template = shadowrocket.SHADOWROCKET_TEMPLATE.read_text()
        with patch.object(shared, "rules", return_value="RULE-SET,https://example.org/r,DIRECT\nFINAL,DIRECT"):
            with self.assertRaisesRegex(ValueError, "expected default"):
                shadowrocket.render_profile(template, shared)

    def test_health(self):
        a, count = parse_list("DOMAIN-SUFFIX,example.org\nIP-CIDR,1.2.3.0/24,no-resolve", 2)
        b, _ = parse_list("DOMAIN-KEYWORD,test", 1)
        self.assertEqual(count, 2)
        ordered = [("a", "one", a), ("b", "two", b)]
        spec = {"domains": {"one": ["test.example.org"], "fallback": ["other.org"]}}
        self.assertTrue(check_domains(ordered, "fallback", spec, str))
        spec["overlaps"] = {"test.example.org": ["two"]}
        self.assertFalse(check_domains(ordered, "fallback", spec, str))
        self.assertTrue(check_domains(ordered[::-1], "fallback", spec, str))
        for content in ("<html>", "IP-CIDR,1.2.3.0/24", "DOMAIN-SUFFIX,", "UNKNOWN,test"):
            with self.assertRaises(ValueError):
                parse_list(content, 1)
        with self.assertRaisesRegex(ValueError, "count"):
            parse_list("DOMAIN,example.org", 10)

    def test_ai_coverage(self):
        exact = "DOMAIN,api.example.com"
        regex = r"DOMAIN-REGEX,^test[0-9]{1,3}\.example$"
        suffix = "DOMAIN-SUFFIX,claude.example"
        sources = {"openai.list": Future(), "anthropic.list": Future()}
        sources["openai.list"].set_result(f"# comment\n{exact}\n{regex}")
        sources["anthropic.list"].set_result(suffix)
        counts = {"openai.list": 2, "anthropic.list": 1}
        category = set()
        parse_list(f"{suffix}\n{regex}\n{exact}", 3, collect=category)
        self.assertFalse(check_ai_coverage(category, sources, counts))
        errors = check_ai_coverage({exact}, sources, counts)
        self.assertEqual(len(errors), 2)
        self.assertIn("openai.list: " + regex, errors[0])
        self.assertIn("anthropic.list: " + suffix, errors[1])
        sources["openai.list"] = Future()
        sources["openai.list"].set_result("# empty")
        self.assertIn("openai.list", check_ai_coverage(category, sources, counts)[0])

    def test_retention(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for i in range(5):
                folder = root / f"tmp{i}"
                (folder / "deployer").mkdir(parents=True)
                (folder / "deploy.py").touch()
            active = root / "tmp0"
            agent.prune_releases(root, active)
            self.assertTrue(active.exists())
            self.assertEqual(len(list(root.glob("tmp*"))), 3)
            recent = json.dumps({"time": datetime.now().astimezone().isoformat()}) + "\n"
            events = root / "deploy.log"
            events.write_text('{"time":"2000-01-01T00:00:00"}\n' + recent)
            errors = root / "agent-error.log"
            errors.write_bytes(b"a" * 20)
            storage.maintain_logs(root, limit=10)
            self.assertEqual(events.read_text(), recent)
            self.assertEqual(errors.stat().st_size, 0)
            self.assertEqual((root / "agent-error.log.1").stat().st_size, 10)

class Upgrade(unittest.TestCase):
    def test_upgrade_preserves_state_and_restores_plist_on_failure(self):
        checkout = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            plist = root / "agent.plist"
            state = {"clash": {"sha": "old"}, "shadowrocket": {"paused": True}}
            storage.save(root / "state.json", state)
            with patch.object(agent, "PLIST", plist), patch.object(agent.sys, "platform", "darwin"), \
                    patch.object(agent.shutil, "which", return_value="/usr/bin/gh"), \
                    patch.object(agent, "unload"), patch.object(agent.subprocess, "run") as run:
                agent.install(root, checkout)
                self.assertEqual(agent.installed_version(), agent.VERSION)
                previous = plist.read_bytes()
                run.side_effect = [None, RuntimeError("bootstrap failed"), None]
                with self.assertRaisesRegex(RuntimeError, "bootstrap failed"):
                    agent.install(root, checkout)
                self.assertEqual(plist.read_bytes(), previous)
                self.assertEqual(storage.load(root / "state.json"), state)
