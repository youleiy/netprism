"""Load typed project settings and resolve shared rule references."""

import re
from pathlib import Path

import yaml

from .validation import validate_url

ROOT = Path(__file__).resolve().parents[1]
SHARED = ROOT / "src/shared"
DNS_CONFIG = SHARED / "dns.yaml"
RESERVED = {"auto", "default", "direct", "reject", "reject-drop", "proxy", "global"}


class ConfigLoader(yaml.SafeLoader):
    """Reject duplicate keys instead of silently overwriting earlier values."""

    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep=deep)
        if len(result) != len(node.value):
            raise ValueError(f"Duplicate YAML key in mapping at {node.start_mark}")
        return result


def load_config(path: Path) -> dict:
    with path.open(encoding="utf-8-sig") as stream:
        data = yaml.load(stream, Loader=ConfigLoader)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a YAML mapping")
    return data


def fill(template, **fields):
    for name, value in fields.items():
        token = f"__{name}__"
        if template.count(token) != 1:
            raise ValueError(f"Expected one {token}")
        template = template.replace(token, value)
    if re.search(r"__[A-Z0-9_]+__", template):
        raise ValueError("Unresolved template placeholder")
    return template


def fields(data, expected, location):
    if not isinstance(data, dict):
        raise ValueError(f"{location}: expected a mapping")
    missing, unknown = set(expected) - data.keys(), data.keys() - set(expected)
    if missing or unknown:
        raise ValueError(f"{location}: missing {list(missing)}, unknown {list(unknown)}")


def text(value, location):
    if not isinstance(value, str) or not value.strip() or value != value.strip() or "\n" in value:
        raise ValueError(f"{location}: expected non-empty single-line text")


def integer(value, location, minimum=1):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{location}: expected an integer >= {minimum}")


def validate_dns(dns):
    fields(dns, {"bootstrap", "proxy-server", "direct", "overseas"}, "dns")
    overseas = dns["overseas"]
    fields(overseas, {"primary", "fallback", "via"}, "dns.overseas")
    for key in ("bootstrap", "proxy-server", "direct", "overseas"):
        values = [overseas["primary"], overseas["fallback"]] if key == "overseas" else dns[key]
        if not isinstance(values, list) or not values:
            raise ValueError(f"dns.{key}: expected a non-empty DNS server list")
        for url in values:
            text(url, f"dns.{key}")
            if not url.startswith("https://") or "#" in url or "," in url:
                raise ValueError(f"dns.{key}: expected a plain DoH endpoint")
            validate_url(url, f"dns.{key}")


def validate_groups(groups):
    fields(groups, {"auto", "regions", "business"}, "proxy-groups")
    auto = groups["auto"]
    fields(auto, {"name", "exclude", "url", "interval", "timeout-seconds", "tolerance"}, "auto")
    text(auto["exclude"], "auto.exclude")
    validate_url(auto["url"], "auto.url")
    for key in ("interval", "timeout-seconds", "tolerance"):
        integer(auto[key], f"auto.{key}", 0 if key == "tolerance" else 1)
    names = {"auto": auto["name"]}
    for section, attr in (("regions", "filter"), ("business", "members")):
        entries = groups[section]
        if not isinstance(entries, dict) or not entries:
            raise ValueError(f"{section}: expected a non-empty mapping")
        for key, group in entries.items():
            text(key, section)
            if not re.fullmatch(r"[\w-]+", key) or key.lower() in RESERVED or key in names:
                raise ValueError(f"{section}: duplicate or invalid group ID {key}")
            fields(group, {"name", attr}, key)
            names[key] = group["name"]
            if section == "regions":
                text(group["filter"], f"{key}.filter")
                try:
                    re.compile(group["filter"])
                except re.error as exc:
                    raise ValueError(f"{key}: invalid region filter") from exc
            else:
                members = group["members"]
                if (not isinstance(members, list) or not members
                        or any(not isinstance(m, str) or m not in {"auto", *groups["regions"]} for m in members)
                        or len(set(members)) != len(members)):
                    raise ValueError(f"{key}: invalid or duplicate members")
    for key, name in names.items():
        text(name, f"{key}.name")
        if name.lower() in RESERVED or re.search(r"[,=#\r]", name):
            raise ValueError(f"{key}: reserved or invalid group name {name}")
    if len(set(names.values())) != len(names):
        raise ValueError("Duplicate group names")
    return names


def business_rules(path: Path) -> list[str]:
    rules = []
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if not re.fullmatch(r"DOMAIN-SUFFIX,(?:[a-z0-9-]+\.)+[a-z]{2,}", line):
            raise ValueError(f"{path}:{number}: invalid business domain rule: {line}")
        if line in rules:
            raise ValueError(f"{path}:{number}: duplicate business rule: {line}")
        rules.append(line)
    if not rules:
        raise ValueError(f"{path}: empty business list")
    return rules


class Shared:
    def __init__(self, groups, routing, dns):
        self.names = validate_groups(groups)
        validate_dns(dns)
        fields(routing, {"default", "suffixes", "business_url"}, "routing")
        self.auto = groups["auto"]
        self.regions = groups["regions"]
        self.business = groups["business"]
        self.dns = dns
        self.names["default"] = self.policy(routing["default"])
        self.policy(dns["overseas"]["via"])
        self.business_url = routing["business_url"]
        if self.business_url is not None:
            text(self.business_url, "business_url")
        if self.business_url and not re.fullmatch(
            r"https://raw\.githubusercontent\.com/[\w-]+/[\w.-]+/main/(?:rules/)?Business\.list",
            self.business_url,
        ):
            raise ValueError("Expected a public GitHub Raw URL for Business.list")
        self.business_rules = business_rules(ROOT / "rules/Business.list")
        self.suffixes = routing["suffixes"]
        if not isinstance(self.suffixes, dict):
            raise ValueError("routing.suffixes: expected a mapping")
        for key, pair in self.suffixes.items():
            text(key, "suffix ID")
            if not isinstance(pair, list) or len(pair) != 2:
                raise ValueError(f"{key}: expected [domain, policy]")
            domain, target = pair
            text(domain, key)
            if not re.fullmatch(r"[\w-]+", key) or not re.fullmatch(r"[\w-]+(?:\.[\w-]+)*", domain):
                raise ValueError(f"Invalid shared suffix: {key} = {domain}")
            self.policy(target)

    def policy(self, key):
        text(key, "policy ID")
        if key == "DIRECT":
            return key
        if key not in self.names:
            raise ValueError(f"Unknown shared policy: {key}")
        return self.names[key]

    def rules(self, text):
        def business(match):
            prefix = match[1] or ""
            if self.business_url:
                source = "business" if prefix else self.business_url
                return f"{prefix}RULE-SET,{source},@platform"
            return "\n".join(f"{prefix}{rule},@platform" for rule in self.business_rules)

        text = re.sub(r"(?m)^([ ]*- )?@business$", business, text)

        def suffix(match):
            if match[1] not in self.suffixes:
                raise ValueError(f"Unknown shared suffix: {match[1]}")
            domain, target = self.suffixes[match[1]]
            return f"DOMAIN-SUFFIX,{domain},{self.policy(target)}"

        text = re.sub(r"(?m)@suffix:([\w-]+)$", suffix, text)
        return re.sub(r"(?m)(?<=,)@([\w-]+)(?=,|$)", lambda m: self.policy(m[1]), text)


def load_shared():
    return Shared(load_config(SHARED / "proxy-groups.yaml"),
                  load_config(SHARED / "routing.yaml"), load_config(DNS_CONFIG))
