"""Shadowrocket Rule-Set profile."""

from pathlib import Path
import re

from .config import ROOT, Shared, fill
from .validation import MOBILE_TYPES, duplicate_rule, parse_rule, validate_graph, validate_url

MOBILE = ROOT / "src/shadowrocket"
SHADOWROCKET_TEMPLATE = MOBILE / "profile.template.conf"
SHADOWROCKET_RULESET_OUTPUT = ROOT / "shadowrocket/shadowrocket-ruleset.conf"


def mobile_dns(shared):
    primary, *fallback = shared.dns["direct"]
    lines = [f"dns-server = {primary}"]
    if fallback:
        lines.append("fallback-dns-server = " + ",".join(fallback))
    lines.append("proxy-dns-server = " + ",".join(shared.dns["proxy-server"]))
    return "\n".join(lines)


def mobile_groups(shared):
    lines = []
    auto = shared.auto
    lines.append(
        f"{auto['name']} = url-test,interval={auto['interval']},tolerance={auto['tolerance']},"
        f"timeout={auto['timeout-seconds']},url={auto['url']},"
        f"policy-regex-filter=(?i)^(?!.*(DIRECT|REJECT|{auto['exclude']})).+$"
    )
    for region in shared.regions.values():
        lines.append(f"{region['name']} = select,policy-regex-filter={region['filter']}")
    lines.append("")
    for group in shared.business.values():
        members = ",".join(shared.policy(k) for k in group["members"])
        lines.append(f"{group['name']} = select,{members}")
    return "\n".join(lines)


def validate_profile(text: str, source: Path, expected_default=None) -> str:
    """Validate rendered rules, retaining original rule-file line numbers."""
    section = ""
    policies = {"DIRECT", "REJECT", "REJECT-DROP"}
    builtins = policies.copy()
    graph = {}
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
            name = name.strip()
            policies.add(name)
            kind, *options = [v.strip() for v in definition.split(",")]
            members = [v for v in options if "=" not in v]
            filters = [v.partition("=")[2] for v in options if v.startswith("policy-regex-filter=")]
            if kind not in {"select", "url-test"} or not (members or filters):
                raise ValueError(f"Invalid or empty group: {name}")
            for pattern in filters:
                if not pattern:
                    raise ValueError(f"Empty filter: {name}")
                try:
                    re.compile(pattern)
                except re.error as exc:
                    raise ValueError(f"Invalid filter: {name}") from exc
            graph[name] = members
        elif raw and not raw.startswith("#") and section == "[Rule]":
            loc = f"{source}:{rule_line}"
            if final:
                raise ValueError(f"{loc}: rule after FINAL/MATCH")
            parts = [part.strip() for part in raw.split(",")]
            kind = parts[0]
            final = kind in {"FINAL", "MATCH"}
            if final:
                if len(parts) != 2:
                    raise ValueError(f"{loc}: invalid final rule")
                target = parts[1]
                if expected_default is not None and target != expected_default:
                    raise ValueError(f"{loc}: expected default {expected_default}")
            else:
                kind, value, action = parse_rule(raw, MOBILE_TYPES, loc)
                target = action[0]
                if kind == "RULE-SET":
                    if len(action) != 1:
                        raise ValueError(f"{loc}: unexpected RULE-SET")
                    validate_url(value, loc)
                    remote += 1
                if duplicate_rule(kind, value, action, loc, seen, keywords):
                    continue
            if target not in policies:
                raise ValueError(f"{loc}: unknown policy {target}")
        result.append(line)
    validate_graph(graph, builtins)
    if not final or not remote:
        raise ValueError(f"{source}: missing FINAL/MATCH or required remote sets")
    return "\n".join(result) + "\n"


def render_profile(template: str, shared: Shared) -> str:
    source = MOBILE / "ruleset.rules"
    text = fill(
        template,
        GROUPS=mobile_groups(shared),
        MOBILE_DNS=mobile_dns(shared),
        RULES=shared.rules(source.read_text(encoding="utf-8-sig").rstrip()),
    )
    return validate_profile(text, source, shared.policy("default"))


def outputs(shared):
    template = SHADOWROCKET_TEMPLATE.read_text(encoding="utf-8")
    return {SHADOWROCKET_RULESET_OUTPUT: render_profile(template, shared)}
