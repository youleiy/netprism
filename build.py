#!/usr/bin/env python3
"""Build the Mac Mihomo script and iPhone Shadowrocket profile.

The two clients deliberately have different rule sources:

* ``rules/managed.rules`` remains the rich, self-contained Shadowrocket list.
* ``rules/mac-custom.rules`` contains only precise Mac overrides. Broad Mac
  domain/IP data is loaded by ``mac/merge.yaml`` Rule Providers.

The renderers preserve section comments and spacing. The Mac renderer drops
rule types that Mihomo cannot consume, normalizes FINAL to MATCH, and maps
legacy PROXY targets to GLOBAL-AUTO.
"""

from __future__ import annotations

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent
IPHONE_RULES_FILE = ROOT / "rules" / "managed.rules"
MAC_RULES_FILE = ROOT / "rules" / "mac-custom.rules"
MAC_TEMPLATE = ROOT / "src" / "auto-proxy-v3.template.js"
IPHONE_TEMPLATE = ROOT / "src" / "shadowrocket.template.conf"
MAC_OUTPUT = ROOT / "mac" / "auto-proxy-v3.js"
IPHONE_OUTPUT = ROOT / "iphone" / "shadowrocket.conf"
DNS_CONFIG_FILE = ROOT / "config" / "dns_config.yaml"
MARKER = "__MANAGED_RULES__"

# Shadowrocket contains a few client-only rules.  These are not valid Mihomo
# routing rules, so they remain in the iPhone output and are skipped on Mac.
MIHOMO_TYPES = {
    "DOMAIN",
    "DOMAIN-SUFFIX",
    "DOMAIN-KEYWORD",
    "IP-CIDR",
    "IP-CIDR6",
    "IP-ASN",
    "GEOIP",
    "GEOSITE",
    "MATCH",
    "FINAL",
    "RULE-SET",
}
RULE_LINE = re.compile(r"^([A-Z][A-Z0-9-]*),(.*)$")


def read_source_lines(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8-sig")
    return text.replace("\r\n", "\n").replace("\r", "\n").splitlines()


def source_entries(path: Path) -> list[str]:
    """Validate and return rules, comments, and blank lines in source order."""
    entries: list[str] = []
    for line_number, raw in enumerate(read_source_lines(path), start=1):
        line = raw.strip()
        if not line:
            entries.append("")
            continue
        if line.startswith("#"):
            entries.append(line)
            continue
        match = RULE_LINE.match(line)
        if not match:
            raise ValueError(f"{path}:{line_number}: invalid rule: {line}")
        entries.append(line.replace("FINAL,PROXY", "FINAL,GLOBAL-AUTO"))
    if not any(entry and not entry.startswith("#") for entry in entries):
        raise ValueError(f"{path}: no rules found")
    return entries


def rule_key(rule: str) -> str:
    """Identify a routing rule by matcher type and matcher value.

    The first occurrence wins. This is important because the curated AI and
    Google overrides appear before the bundled default sections.
    """
    parts = rule.split(",")
    if len(parts) < 2:
        return rule
    return parts[0].upper() + "," + parts[1].lower()


def unique_entries(entries: list[str]) -> list[str]:
    """Remove duplicate matchers and redundant bundled sections.

    The source profile intentionally keeps the original Shadowrocket sections
    for reference.  The curated Google and ChatGPT blocks near the top are
    authoritative, so the later bundled sections with the same headings are
    omitted from generated outputs.  This prevents iPhone from receiving a
    second copy of the same large rule blocks.
    """
    result: list[str] = []
    seen: set[str] = set()
    duplicate_count = 0
    skipped_sections: list[str] = []
    skip_section = False
    for entry in entries:
        # The bundled profile has full Google and ChatGPT sections later in
        # the file. Their rules are already covered by the curated sections
        # at the top. Skip the entire section, not only its heading; this is
        # especially important for the iPhone output where all rules remain
        # client-valid.
        if entry in {"# Google", "# ChatGPT"}:
            skip_section = True
            skipped_sections.append(entry[2:])
            continue
        if skip_section:
            if entry.startswith("#"):
                skip_section = False
            else:
                continue
        if not entry or entry.startswith("#"):
            result.append(entry)
            continue
        key = rule_key(entry)
        if key in seen:
            duplicate_count += 1
            continue
        seen.add(key)
        result.append(entry)
    while result and result[-1] == "":
        result.pop()
    if duplicate_count:
        print(f"Removed {duplicate_count} duplicate matchers")
    if skipped_sections:
        print("Skipped redundant bundled sections: " + ", ".join(skipped_sections))
    return result


def mac_rule_entries(entries: list[str]) -> list[str]:
    """Render source comments plus Mihomo-compatible rules for the Mac file."""
    result: list[str] = []
    skipped: list[str] = []
    for entry in entries:
        if not entry or entry.startswith("#"):
            result.append(entry)
            continue
        rule_type = entry.split(",", 1)[0].upper()
        if rule_type not in MIHOMO_TYPES:
            skipped.append(entry)
            continue
        rule = entry
        if rule_type == "FINAL":
            rule = "MATCH," + rule.split(",", 1)[1]
        parts = rule.split(",")
        if len(parts) >= 3 and parts[2] == "PROXY":
            parts[2] = "GLOBAL-AUTO"
            rule = ",".join(parts)
        result.append(rule)
    while result and result[-1] == "":
        result.pop()
    if skipped:
        print(f"Mac: skipped {len(skipped)} Shadowrocket-only rules")
    return result


def render_mac_rules(entries: list[str]) -> str:
    """Create a readable JavaScript array with comments between sections."""
    lines = ["["]
    rule_positions: list[int] = []
    for entry in entries:
        if not entry:
            if lines[-1] != "":
                lines.append("")
            continue
        if entry.startswith("#"):
            lines.append("  // " + entry[1:].lstrip())
            continue
        rule_positions.append(len(lines))
        lines.append("  " + json.dumps(entry, ensure_ascii=False) + ",")
    if rule_positions:
        lines[rule_positions[-1]] = lines[rule_positions[-1]].rstrip(",")
    lines.append("]")
    return "\n".join(lines)


def render(template_path: Path, marker_value: str) -> str:
    template = template_path.read_text(encoding="utf-8")
    if template.count(MARKER) != 1:
        raise ValueError(f"{template_path}: expected exactly one {MARKER} marker")
    return template.replace(MARKER, marker_value).rstrip() + "\n"


def build() -> None:
    if not DNS_CONFIG_FILE.is_file():
        raise FileNotFoundError(
            f"{DNS_CONFIG_FILE}: managed Clash Verge DNS config is missing"
        )

    iphone_entries = unique_entries(source_entries(IPHONE_RULES_FILE))
    mac_source_entries = unique_entries(source_entries(MAC_RULES_FILE))
    iphone = [
        entry for entry in iphone_entries if entry and not entry.startswith("#")
    ]
    mac_entries = mac_rule_entries(mac_source_entries)
    mac_count = sum(
        1 for entry in mac_entries if entry and not entry.startswith("#")
    )

    mac_json = render_mac_rules(mac_entries)
    iphone_text = "\n".join(iphone_entries).rstrip()

    MAC_OUTPUT.write_text(render(MAC_TEMPLATE, mac_json), encoding="utf-8")
    IPHONE_OUTPUT.write_text(render(IPHONE_TEMPLATE, iphone_text), encoding="utf-8")

    print(f"Built Mac: {MAC_OUTPUT} ({mac_count} rules)")
    print(f"Built iPhone: {IPHONE_OUTPUT} ({len(iphone)} rules)")
    print(f"Managed DNS config: {DNS_CONFIG_FILE}")


if __name__ == "__main__":
    build()
