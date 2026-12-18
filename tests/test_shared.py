import unittest

import yaml

from builder import clash, config, shadowrocket


class SharedTests(unittest.TestCase):
    def setUp(self):
        self.shared = config.load_shared()

    def profile(self):
        template = shadowrocket.SHADOWROCKET_TEMPLATE.read_text()
        return shadowrocket.render_profile(template, self.shared)

    def test_resolvers(self):
        self.shared.dns["direct"] = ["https://local.example/query"]
        self.shared.dns["bootstrap"] = ["https://boot.example/query"]
        self.shared.dns["proxy-server"] = ["https://node.example/query"]
        outputs = clash.outputs(self.shared)
        dns = yaml.safe_load(outputs[clash.CLASH_DNS_OUTPUT])["dns"]
        self.assertEqual(dns["nameserver-policy"]["geosite:cn"], ["https://local.example/query#DIRECT"])
        self.assertEqual(dns["default-nameserver"], ["https://boot.example/query"])
        self.assertEqual(dns["proxy-server-nameserver"], ["https://node.example/query#DIRECT"])
        profile = self.profile()
        self.assertIn("dns-server = https://local.example/query\n", profile)
        self.assertIn("proxy-dns-server = https://node.example/query\n", profile)
        self.assertNotIn("fallback-dns-server", profile)
        self.assertNotIn(self.shared.dns["overseas"]["primary"], profile)

    def test_groups_and_timeout_units(self):
        self.shared.auto["timeout-seconds"] = 7
        self.shared.regions["sg"]["filter"] = "ExampleRegion"
        self.shared.business["fallback"]["members"] = ["us", "sg"]
        outputs = clash.outputs(self.shared)
        groups = yaml.safe_load(outputs[clash.CLASH_MERGE_OUTPUT])["proxy-groups"]
        profile = self.profile()
        self.assertIn("timeout=7,", profile)
        self.assertIn("policy-regex-filter=ExampleRegion", profile)
        for group in groups:
            self.assertIn(group["name"] + " = ", profile)
            if "proxies" in group:
                self.assertIn(group["name"] + " = select," + ",".join(group["proxies"]) + "\n", profile)
        self.assertEqual(groups[0]["timeout"], 7000)
        self.assertEqual(groups[1]["filter"], "ExampleRegion")

    def test_unmatched_traffic_uses_independent_selector(self):
        sg, auto, us = "🇸🇬📌 SG-FIXED", "🌍 GLOBAL-AUTO", "🇺🇸📌 US-FIXED"
        choices = [sg, auto, us]
        merge = yaml.safe_load(clash.outputs(self.shared)[clash.CLASH_MERGE_OUTPUT])
        groups = {g["name"]: g for g in merge["proxy-groups"]}
        self.assertEqual(set(groups), {auto, sg, us, "🤖 AI", "🧩 PLATFORM", "🛟 FALLBACK"})
        self.assertEqual(merge["rules"][-1], "MATCH,🛟 FALLBACK")
        self.assertEqual(groups["🛟 FALLBACK"]["type"], "select")
        self.assertEqual(groups["🛟 FALLBACK"]["proxies"], choices)
        self.assertEqual(groups["🤖 AI"]["proxies"], [sg])
        self.assertEqual(groups["🧩 PLATFORM"]["proxies"], [us])
        profile = self.profile()
        self.assertIn("🛟 FALLBACK = select," + ",".join(choices) + "\n", profile)
        self.assertIn("FINAL,🛟 FALLBACK\n", profile)
        self.assertIn(f"🤖 AI = select,{sg}\n", profile)
        self.assertIn(f"🧩 PLATFORM = select,{us}\n", profile)

    def test_suffix_scope_and_fallback(self):
        self.shared.suffixes["local"] = ["test.example", "ai"]
        self.shared.names["default"] = self.shared.policy("us")
        merge = clash.outputs(self.shared)[clash.CLASH_MERGE_OUTPUT]
        profile = self.profile()
        rule = "DOMAIN-SUFFIX,test.example,🤖 AI"
        self.assertIn(rule, merge)
        self.assertIn(rule, profile)
        self.assertNotIn("PROXY = select,", profile)
        self.assertIn("MATCH,🇺🇸📌 US-FIXED", merge)
        self.assertIn("FINAL,🇺🇸📌 US-FIXED", profile)

    def test_remote_business_rules(self):
        url = "https://raw.githubusercontent.com/example/project/main/rules/Business.list"
        routing = config.load_config(config.SHARED / "routing.yaml")
        routing["business_url"] = url
        self.shared = config.Shared(config.load_config(config.SHARED / "proxy-groups.yaml"),
                                    routing, config.load_config(config.DNS_CONFIG))
        merge = yaml.safe_load(clash.outputs(self.shared)[clash.CLASH_MERGE_OUTPUT])
        provider = merge["rule-providers"]["business"]
        self.assertEqual((provider["url"], provider["behavior"], provider["format"]), (url, "classical", "text"))
        self.assertIn("RULE-SET,business,🧩 PLATFORM", merge["rules"])
        self.assertIn(f"RULE-SET,{url},🧩 PLATFORM", self.profile().splitlines())

    def test_business_rules_share_platform(self):
        self.shared.business_url = None
        self.shared.business_rules = ["DOMAIN-SUFFIX,sign.example", "DOMAIN-SUFFIX,contract.example"]
        for output in (clash.outputs(self.shared)[clash.CLASH_MERGE_OUTPUT], self.profile()):
            for rule in self.shared.business_rules:
                self.assertEqual(output.count(f"{rule},🧩 PLATFORM"), 1)
                self.assertLess(output.index(rule), output.index("GEOIP,CN,"))

    def test_invalid_policy(self):
        with self.assertRaisesRegex(ValueError, "Unknown shared policy"):
            self.shared.rules("DOMAIN,example.org,@unknown")
