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
        self.assertEqual(self.shared.rules("@suffix:local"), rule)
        self.assertNotIn("PROXY = select,", profile)
        self.assertIn("MATCH,🇺🇸📌 US-FIXED", merge)
        self.assertIn("FINAL,🇺🇸📌 US-FIXED", profile)

    def test_shared_rule_lists(self):
        merge = yaml.safe_load(clash.outputs(self.shared)[clash.CLASH_MERGE_OUTPUT])
        profile = self.profile().splitlines()
        seen = set()
        for name, key, target in [
            ("ChinaPartners", "china-partners", "DIRECT"),
            ("Business", "business", "🧩 PLATFORM"),
        ]:
            url = f"https://raw.githubusercontent.com/youleiy/netprism/main/rules/{name}.list"
            lines = (config.ROOT / "rules" / f"{name}.list").read_text().splitlines()
            rules = [line for line in lines if line and not line.startswith("#")]
            self.assertTrue(rules)
            for rule in rules:
                self.assertRegex(rule, r"^DOMAIN(?:-SUFFIX)?,(?:[a-z0-9-]+\.)+[a-z]{2,}$")
                self.assertNotIn(rule, seen)
                seen.add(rule)
            provider = merge["rule-providers"][key]
            self.assertEqual((provider["url"], provider["behavior"], provider["format"]),
                             (url, "classical", "text"))
            self.assertIn(f"RULE-SET,{key},{target}", merge["rules"])
            self.assertIn(f"RULE-SET,{url},{target}", profile)

    def test_mmp_domain_scope(self):
        from rule_health import parse_list

        content = (config.ROOT / "rules/Business.list").read_text()
        baseline = config.load_config(config.ROOT / "automation/rule-health.yaml")["counts"]["Business.list"]
        index, _ = parse_list(content, baseline)
        for domain in ("appsflyer.com", "adjust.com", "singular.net"):
            self.assertTrue(index.matches(domain))
            self.assertTrue(index.matches("app." + domain))
            self.assertFalse(index.matches("other" + domain))
        for host in ("test.onelink.me", "test.sng.link"):
            self.assertFalse(index.matches(host))

    def test_meta_and_ad_platforms(self):
        merge = yaml.safe_load(clash.outputs(self.shared)[clash.CLASH_MERGE_OUTPUT])
        rules = merge["rules"]
        self.assertIn("GEOSITE,meta,🧩 PLATFORM", rules)
        for lines in (rules, self.profile().splitlines()):
            platform = [i for i, r in enumerate(lines) if r.endswith(",🧩 PLATFORM")]
            ai = [i for i, r in enumerate(lines) if r.endswith(",🤖 AI")]
            self.assertEqual(len(ai), 1)
            self.assertIn("category-ai-!cn", lines[ai[0]])
            self.assertLess(max(platform), min(ai))
        self.assertIn("/classical/meta.list,🧩 PLATFORM", self.profile())
        entries = (config.ROOT / "rules/Business.list").read_text().splitlines()
        for domain in ("applovin.com", "axon.ai", "unity.com", "unity3d.com"):
            self.assertIn(f"DOMAIN-SUFFIX,{domain}", entries)

    def test_partner_priority(self):
        merge = yaml.safe_load(clash.outputs(self.shared)[clash.CLASH_MERGE_OUTPUT])
        self.assertLess(merge["rules"].index("RULE-SET,china-partners,DIRECT"),
                        merge["rules"].index("RULE-SET,business,🧩 PLATFORM"))
        profile = self.profile()
        self.assertLess(profile.index("ChinaPartners.list,DIRECT"), profile.index("Business.list,"))

    def test_invalid_policy(self):
        with self.assertRaisesRegex(ValueError, "Unknown shared policy"):
            self.shared.rules("DOMAIN,example.org,@unknown")
