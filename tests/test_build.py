import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import build
from builder import config, shadowrocket


def offline_route(host):
    """Evaluate only the domain rules and fallback in the offline profile."""
    for line in shadowrocket.SHADOWROCKET_OUTPUT.read_text().split("[Rule]\n")[1].splitlines():
        kind, *args = line.split(",")
        if kind == "FINAL":
            return args[0]
        if kind == "DOMAIN" and args[0] == host:
            return args[1]
        if kind == "DOMAIN-SUFFIX" and ("." + host).endswith("." + args[0]):
            return args[1]
        if kind == "DOMAIN-KEYWORD" and args[0] in host:
            return args[1]


class ProfileTests(unittest.TestCase):
    def test_routes(self):
        for policy, hosts in {
            "DIRECT": ["images-cn.ssl-images-amazon.com", "apple.com", "bilibili.com", "osaka.cn"],
            "🤖 AI": ["chatgpt.com", "claude.ai", "copilot.microsoft.com", "copilot.com", "githubcopilot.com"],
            "🧩 PLATFORM": ["gemini.google.com", "google.com", "video.google.com",
                           "googlevideo.com", "copilot.bing.com", "other.ssl-images-amazon.com"],
            "🛟 FALLBACK": ["unmatched.example", "telegram.org", "youtube.com", "instagram.com"],
            "PROXY": ["cdn.akamai.net"],
        }.items():
            for host in hosts:
                with self.subTest(host=host):
                    self.assertEqual(offline_route(host), policy)

    def test_rewrite(self):
        for path in (shadowrocket.SHADOWROCKET_OUTPUT, shadowrocket.SHADOWROCKET_RULESET_OUTPUT):
            patterns = [line.split()[0] for line in path.read_text().splitlines()
                        if line.startswith("^https?")]
            for host in ("g.cn", "www.google.cn", "gacn", "wwwXgoogle.cn"):
                matched = any(re.match(p, f"https://{host}/test") for p in patterns)
                self.assertEqual(matched, host in {"g.cn", "www.google.cn"})

    def test_invalid_rules(self):
        for rules in ["DOMAIN,a,BAD\nFINAL,DIRECT", "DOMAIN,a,DIRECT",
                      "FINAL,DIRECT\nDOMAIN,a,DIRECT", "MATCH,DIRECT\nFINAL,DIRECT",
                      "IP-CIDR,10.0.0.0/34,DIRECT\nFINAL,DIRECT",
                      "DOMAIN,a,DIRECT\nDOMAIN,A,REJECT\nFINAL,DIRECT"]:
            with self.subTest(rules=rules), self.assertRaises(ValueError):
                shadowrocket.validate_profile("[Rule]\n" + rules, Path("test"), False)

    def test_remote(self):
        for url in ["https://", "https://bad host", "ftp://host", "https://host:99999"]:
            with self.subTest(url=url), self.assertRaises(ValueError):
                shadowrocket.validate_profile(f"[Rule]\nRULE-SET,{url},DIRECT\nFINAL,DIRECT",
                                       Path("test"), True)

    def test_group_reference(self):
        text = "[Proxy Group]\nAI = select,missing\n[Rule]\nFINAL,AI"
        with self.assertRaisesRegex(ValueError, "missing"):
            shadowrocket.validate_profile(text, Path("test"), False)

    def test_duplicates(self):
        result = shadowrocket.validate_profile("[Rule]\nDOMAIN,a,DIRECT\nDOMAIN,a,DIRECT\nFINAL,DIRECT",
                                        Path("test"), False)
        self.assertEqual(result.count("DOMAIN,a,DIRECT"), 1)

    def test_shadowing(self):
        for kind in ["DOMAIN-KEYWORD", "DOMAIN-SUFFIX"]:
            with self.assertWarnsRegex(UserWarning, "test:2.*test:1"):
                shadowrocket.validate_profile(f"[Rule]\n{kind},example,DIRECT\nDOMAIN,a.example,REJECT\nFINAL,DIRECT",
                                       Path("test"), False)

    def test_template(self):
        template = shadowrocket.SHADOWROCKET_TEMPLATE.read_text()
        for invalid in [template + "__UNKNOWN__", template.replace("__MOBILE_DNS__", "")]:
            with self.assertRaises(ValueError):
                shadowrocket.render_profile(invalid, config.load_shared(), False)

    def test_yaml(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dns.yaml"
            path.write_text(config.DNS_CONFIG.read_text().replace(
                "  - https://223.5.5.5/dns-query", '  - "https://223.5.5.5/dns-query" # comment'))
            expected = shadowrocket.mobile_dns(config.load_shared())
            with patch.object(config, "DNS_CONFIG", path):
                self.assertEqual(shadowrocket.mobile_dns(config.load_shared()), expected)
            path.write_text("dns:\n  enable: true\n  enable: false\n")
            with self.assertRaises(ValueError):
                config.load_config(path)

    def test_check_does_not_write(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile"
            path.write_text("old")
            with patch.object(shadowrocket, "SHADOWROCKET_OUTPUT", path), self.assertRaises(SystemExit):
                build.build(check=True)
            self.assertEqual(path.read_text(), "old")
