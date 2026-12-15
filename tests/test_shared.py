import unittest

import yaml

from builder import clash, config, shadowrocket


class SharedTests(unittest.TestCase):
    def setUp(self):
        self.shared = config.load_shared()

    def profiles(self):
        template = shadowrocket.SHADOWROCKET_TEMPLATE.read_text()
        return [shadowrocket.render_profile(template, self.shared, compact) for compact in (False, True)]

    def test_resolvers(self):
        self.shared.dns["direct"] = ["https://local.example/query"]
        self.shared.dns["bootstrap"] = ["https://boot.example/query"]
        self.shared.dns["proxy-server"] = ["https://node.example/query"]
        outputs = clash.outputs(self.shared)
        dns = yaml.safe_load(outputs[clash.CLASH_DNS_OUTPUT])["dns"]
        self.assertEqual(dns["nameserver-policy"]["geosite:cn"], ["https://local.example/query#DIRECT"])
        self.assertEqual(dns["default-nameserver"], ["https://boot.example/query"])
        self.assertEqual(dns["proxy-server-nameserver"], ["https://node.example/query#DIRECT"])
        for profile in self.profiles():
            self.assertIn("dns-server = https://local.example/query\n", profile)
            self.assertIn("proxy-dns-server = https://node.example/query\n", profile)
            self.assertNotIn("fallback-dns-server", profile)
            self.assertNotIn(self.shared.dns["overseas"]["primary"], profile)

    def test_groups_and_timeout_units(self):
        self.shared.auto["timeout-seconds"] = 7
        self.shared.regions["sg"]["filter"] = "ExampleRegion"
        self.shared.business["media"]["members"] = ["us", "sg"]
        outputs = clash.outputs(self.shared)
        groups = yaml.safe_load(outputs[clash.CLASH_MERGE_OUTPUT])["proxy-groups"]
        for profile in self.profiles():
            self.assertIn("timeout=7,", profile)
            self.assertIn("policy-regex-filter=ExampleRegion", profile)
            for group in groups:
                self.assertIn(group["name"] + " = ", profile)
                if "proxies" in group:
                    self.assertIn(group["name"] + " = select," + ",".join(group["proxies"]) + "\n", profile)
        self.assertEqual(groups[0]["timeout"], 7000)
        self.assertEqual(groups[1]["filter"], "ExampleRegion")

    def test_unmatched_traffic_uses_independent_selector(self):
        for region in ("sg", "us"):
            with self.subTest(region=region):
                if region == "us":
                    self.shared.business["fallback"]["members"] = ["us"]
                upstream = self.shared.policy(region)
                merge = yaml.safe_load(clash.outputs(self.shared)[clash.CLASH_MERGE_OUTPUT])
                groups = {g["name"]: g for g in merge["proxy-groups"]}
                self.assertEqual(merge["rules"][-1], "MATCH,🛟 FALLBACK")
                self.assertEqual(groups["🛟 FALLBACK"]["type"], "select")
                self.assertEqual(groups["🛟 FALLBACK"]["proxies"], [upstream])
                self.assertEqual(groups["🤖 AI"]["proxies"], [self.shared.policy("sg")])
                for profile in self.profiles():
                    self.assertIn(f"🛟 FALLBACK = select,{upstream}\n", profile)
                    self.assertIn("FINAL,🛟 FALLBACK\n", profile)

    def test_suffix_scope_and_fallback(self):
        self.shared.suffixes["docusign"] = ["test.example", "media"]
        self.shared.names["default"] = self.shared.policy("us")
        merge = clash.outputs(self.shared)[clash.CLASH_MERGE_OUTPUT]
        offline, compact = self.profiles()
        rule = "DOMAIN-SUFFIX,test.example,🎬 MEDIA"
        self.assertIn(rule, merge)
        self.assertNotIn(rule, offline)
        self.assertIn(rule, compact)
        self.assertIn("PROXY = select,🇸🇬📌 SG-FIXED", offline)
        self.assertNotIn("PROXY = select,", compact)
        self.assertIn("MATCH,🇺🇸📌 US-FIXED", merge)
        for profile in (offline, compact):
            self.assertIn("FINAL,🇺🇸📌 US-FIXED", profile)

    def test_invalid_policy(self):
        with self.assertRaisesRegex(ValueError, "Unknown shared policy"):
            self.shared.rules("DOMAIN,example.org,@unknown")
