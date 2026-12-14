import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import yaml

from builder import clash, config, shadowrocket, validation


class RuleValidationTests(unittest.TestCase):
    def setUp(self):
        self.shared = config.load_shared()
        profiles = clash.outputs(self.shared)
        self.merge = yaml.safe_load(profiles[clash.CLASH_MERGE_OUTPUT])
        self.dns = yaml.safe_load(profiles[clash.CLASH_DNS_OUTPUT])

    def validate(self):
        validation.validate_clash(self.merge, self.dns, self.shared.policy("default"))

    def test_clash_invalid_rules(self):
        for rule in ["MATCH,DIRECT", "RULE-SET,missing,DIRECT", "IP-CIDR,10.0.0.0/44,DIRECT",
                     "DOMIAN,example,DIRECT", "DOMAIN,example", "DOMAIN,example,missing",
                     "DOMAIN,example,DIRECT,no-resolve", "IP-CIDR6,10.0.0.0/8,DIRECT",
                     "IP-CIDR,::1/128,DIRECT", "GEOSITE,cn,DIRECT"]:
            with self.subTest(rule=rule):
                self.merge["rules"].insert(0, rule)
                with self.assertRaises(ValueError):
                    self.validate()
                self.merge["rules"].pop(0)

    def test_clash_missing_final(self):
        self.merge["rules"].pop()
        with self.assertRaises(ValueError):
            self.validate()

    def test_clash_shadowing(self):
        self.merge["rules"][:0] = ["DOMAIN-SUFFIX,example,DIRECT", "DOMAIN,a.example,REJECT"]
        with self.assertWarnsRegex(UserWarning, "shadowed"):
            self.validate()

    def test_dns_target(self):
        self.dns["dns"]["nameserver"][0] = "https://resolver.example/dns-query#missing"
        with self.assertRaisesRegex(ValueError, "DNS policy"):
            self.validate()

    def test_shadowrocket_type_and_family(self):
        for rule in ["DOMIAN,x,DIRECT", "IP-CIDR6,10.0.0.0/8,DIRECT", "IP-CIDR,::1/128,DIRECT"]:
            with self.subTest(rule=rule), self.assertRaises(ValueError):
                shadowrocket.validate_profile(f"[Rule]\n{rule}\nFINAL,DIRECT", Path("test"), False)


class SettingsTests(unittest.TestCase):
    def test_invalid_groups(self):
        groups = config.load_config(config.SHARED / "proxy-groups.yaml")
        for key, value in [("unknown", True), ("name", ""), ("name", "DIRECT"),
                           ("members", "sg"), ("members", []), ("members", ["sg", "sg"]),
                           ("members", ["missing"])]:
            invalid = deepcopy(groups)
            invalid["business"]["ai"][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                config.validate_groups(invalid)
        groups["regions"]["default"] = groups["regions"].pop("sg")
        with self.assertRaises(ValueError):
            config.validate_groups(groups)

    def test_missing_and_invalid_settings(self):
        for key, value in [("interval", False), ("timeout-seconds", 0), ("tolerance", -1)]:
            groups = config.load_config(config.SHARED / "proxy-groups.yaml")
            groups["auto"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                config.validate_groups(groups)
        del groups["auto"]["url"]
        with self.assertRaisesRegex(ValueError, "missing"):
            config.validate_groups(groups)

    def test_bootstrap(self):
        dns = config.load_config(config.DNS_CONFIG)
        self.assertEqual(dns["bootstrap"], dns["proxy-server"])
        for value in [[], "invalid", ["https://"], ["https://dns.example#DIRECT"]]:
            dns["bootstrap"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                config.validate_dns(dns)

    def test_client_settings(self):
        shared = config.load_shared()
        settings = config.load_config(clash.CLASH / "group-settings.yaml")
        settings["url-test"]["max-failed-times"] = 5
        with patch.object(clash, "load_config", return_value=settings):
            groups = yaml.safe_load(clash.clash_groups(shared))
            self.assertEqual(groups[0]["max-failed-times"], 5)
            settings["url-test"]["lazy"] = "yes"
            with self.assertRaises(ValueError):
                clash.group_settings()
        with patch.object(shadowrocket, "load_config", return_value={"legacy-proxy": "bad"}):
            with self.assertRaises(ValueError):
                shadowrocket.mobile_groups(shared, False)

    def test_shared_order(self):
        shared = config.load_shared()
        shared.business = dict(reversed(shared.business.items()))
        shared.regions = dict(reversed(shared.regions.items()))
        expected = [shared.auto["name"]] + [
            group["name"] for group in [*shared.regions.values(), *shared.business.values()]
        ]
        self.assertEqual([g["name"] for g in yaml.safe_load(clash.clash_groups(shared))], expected)
        for compact in (True, False):
            groups = shadowrocket.mobile_groups(shared, compact)
            names = [line.split(" = ")[0] for line in groups.splitlines() if line]
            self.assertEqual(names, expected if compact else expected + ["PROXY"])
