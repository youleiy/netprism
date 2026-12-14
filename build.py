#!/usr/bin/env python3
"""Build the Mac Merge and iPhone Shadowrocket profiles.

Mac runtime settings and routing policy are maintained separately, then merged
into ``clash/merge.yaml``. DNS remains a separate per-subscription Clash Verge
override. The iPhone profile remains self-contained
and is built from ``rules/managed.rules``. A second compact iPhone profile
delegates service matching to remote Shadowrocket Rule-Sets.
"""

from __future__ import annotations

import argparse
import ipaddress
import re
import tempfile
import warnings
from pathlib import Path
from urllib.parse import urlsplit

import yaml


ROOT = Path(__file__).resolve().parent
SHADOWROCKET_RULES_FILE = ROOT / "rules" / "managed.rules"
CLASH_RUNTIME = ROOT / "config" / "runtime_config.yaml"
CLASH_POLICY = ROOT / "src" / "merge-policy.yaml"
SHADOWROCKET_TEMPLATE = ROOT / "src" / "shadowrocket.template.conf"
SHADOWROCKET_RULESETS = ROOT / "src" / "shadowrocket-ruleset.rules"
CLASH_MERGE_OUTPUT = ROOT / "clash" / "merge.yaml"
SHADOWROCKET_OUTPUT = ROOT / "shadowrocket" / "shadowrocket.conf"
SHADOWROCKET_RULESET_OUTPUT = ROOT / "shadowrocket" / "shadowrocket-ruleset.conf"
DNS_CONFIG = ROOT / "config/dns_config.yaml"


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


def build_clash_merge() -> str:
    overlap = load_config(CLASH_RUNTIME).keys() & load_config(CLASH_POLICY).keys()
    if overlap:
        raise ValueError(f"Duplicate Mac keys: {sorted(overlap)}")
    text = "\n\n".join(path.read_text(encoding="utf-8-sig").rstrip()
                       for path in (CLASH_RUNTIME, CLASH_POLICY)) + "\n"
    yaml.load(text, Loader=ConfigLoader)
    return text


def validate_url(url: str, location: str) -> None:
    parsed = urlsplit(url)
    if parsed.port == 0:
        raise ValueError(f"{location}: invalid port")
    if (parsed.scheme not in {"https", "http"} or not parsed.hostname
            or re.search(r"\s", url) or parsed.username is not None):
        raise ValueError(f"{location}: invalid URL {url}")


def mobile_dns() -> str:
    dns = load_config(DNS_CONFIG)["dns"]

    def servers(values: list[str]) -> list[str]:
        if not isinstance(values, list) or not values:
            raise ValueError("Expected a non-empty DNS server list")
        for value in values:
            if not isinstance(value, str) or not (
                value.startswith("https://") and value.endswith("#DIRECT")
            ):
                raise ValueError(f"Expected direct DoH server: {value}")
            validate_url(value, str(DNS_CONFIG))
        return [value.removesuffix("#DIRECT") for value in values]

    primary, *fallback = servers(dns["nameserver-policy"]["geosite:cn"])
    nodes = servers(dns["proxy-server-nameserver"])
    lines = [f"dns-server = {primary}"]
    if fallback:
        lines.append("fallback-dns-server = " + ",".join(fallback))
    lines.append("proxy-dns-server = " + ",".join(nodes))
    return "\n".join(lines)


def duplicate_rule(kind, value, action, loc, seen, keywords) -> bool:
    """Reject conflicting matches and warn about broader earlier policies."""
    if kind.startswith("DOMAIN"):
        value = value.lower()
    key = kind, value

    if key in seen:
        previous, previous_action = seen[key]
        if previous_action != action or kind == "RULE-SET":
            raise ValueError(f"{loc}: {key} conflicts with {previous}")
        return True
    if kind in {"DOMAIN", "DOMAIN-SUFFIX"}:
        labels = value.split(".")
        parents = [("DOMAIN-SUFFIX", ".".join(labels[i:]))
                   for i in range(len(labels))]
        parents.extend(key for word, key in keywords.items() if word in value)
        for parent in parents:
            if parent in seen and seen[parent][1] != action:
                warnings.warn(f"{loc}: {value} shadowed by {seen[parent][0]}")
                break
    elif kind == "DOMAIN-KEYWORD":
        keywords[value] = key
    seen[key] = loc, action
    return False


def validate_profile(text: str, source: Path, compact: bool) -> str:
    """Validate rendered rules, retaining original rule-file line numbers."""
    section = ""
    policies = {"DIRECT", "REJECT", "REJECT-DROP"}
    references = set()
    seen = {}
    keywords = {}
    result = []
    final = False
    remote = 0
    rule_line = 0
    for line in text.splitlines():
        if section == "[Rule]":
            rule_line += 1
        raw = line.strip()
        if raw.startswith("[") and raw.endswith("]"):
            section = raw
        elif raw and not raw.startswith("#") and section == "[Proxy Group]":
            name, _, definition = raw.partition("=")
            if not name.strip() or not definition.strip() or name.strip() in policies:
                raise ValueError(f"Invalid or duplicate group: {line}")
            policies.add(name.strip())
            for member in definition.split(",")[1:]:
                if "=" not in member:
                    references.add(member.strip())
        elif raw and not raw.startswith("#") and section == "[Rule]":
            loc = f"{source}:{rule_line}"
            if final:
                raise ValueError(f"{loc}: rule after FINAL/MATCH")
            parts = [part.strip() for part in raw.split(",")]
            kind = parts[0]
            final = kind in {"FINAL", "MATCH"}
            if not all(parts) or not re.fullmatch("[A-Z][A-Z0-9-]*", kind):
                raise ValueError(f"{loc}: invalid rule {line}")
            if final:
                if len(parts) != 2:
                    raise ValueError(f"{loc}: invalid final rule")
                target = parts[1]
            else:
                if len(parts) < 3 or parts[3:] not in ([], ["no-resolve"]):
                    raise ValueError(f"{loc}: invalid rule {line}")
                _, value, target = parts[:3]
                if kind == "RULE-SET":
                    if not compact or len(parts) != 3:
                        raise ValueError(f"{loc}: unexpected RULE-SET")
                    validate_url(value, loc)
                    remote += 1
                if kind in {"IP-CIDR", "IP-CIDR6"}:
                    try:
                        ipaddress.ip_network(value)
                    except ValueError as exc:
                        raise ValueError(f"{loc}: {exc}") from exc
                if duplicate_rule(kind, value, parts[2:], loc, seen, keywords):
                    continue
            if target not in policies:
                raise ValueError(f"{loc}: unknown policy {target}")
        result.append(line)
    if references - policies:
        raise ValueError(f"Unknown group members: {sorted(references - policies)}")
    if not final or (compact and not remote):
        raise ValueError(f"{source}: missing FINAL/MATCH or required remote sets")
    return "\n".join(result) + "\n"


def render_profile(template: str, dns: str, compact: bool) -> str:
    source = SHADOWROCKET_RULESETS if compact else SHADOWROCKET_RULES_FILE
    fields = {
        "__DESCRIPTION__": ("Compact Shadowrocket profile using remote Rule-Sets."
                            if compact else "Self-contained Shadowrocket profile generated by build.py."),
        "__LEGACY_GROUP__": "" if compact else "\nPROXY = select,📌 SG-FIXED",
        "__MOBILE_DNS__": dns,
        "__MANAGED_RULES__": source.read_text(encoding="utf-8-sig").rstrip(),
    }
    for token, value in fields.items():
        if template.count(token) != 1:
            raise ValueError(f"Expected one {token}")
        template = template.replace(token, value)
    if re.search(r"__[A-Z0-9_]+__", template):
        raise ValueError("Unresolved template placeholder")
    return validate_profile(template, source, compact)


def build(check=False) -> None:
    template = SHADOWROCKET_TEMPLATE.read_text(encoding="utf-8")
    dns = mobile_dns()
    outputs = {
        CLASH_MERGE_OUTPUT: build_clash_merge(),
        SHADOWROCKET_OUTPUT: render_profile(template, dns, False),
        SHADOWROCKET_RULESET_OUTPUT: render_profile(template, dns, True),
    }
    for path, text in outputs.items():
        if path.exists() and path.read_bytes() == text.encode():
            continue
        if check:
            raise SystemExit(f"Stale or missing output: {path}")
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as directory:
            temp = Path(directory) / path.name
            temp.write_bytes(text.encode())
            temp.replace(path)
    print("All profiles validated and up to date.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Verify outputs without writing")
    build(parser.parse_args().check)
