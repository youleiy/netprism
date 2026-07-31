#!/usr/bin/env python3
"""Build the Mac Mihomo script and iPhone Shadowrocket profile.

Mac routing rules are maintained in mac/merge.yaml. The generated Mac
script only creates dynamic proxy groups, so the build no longer embeds a
large managed-rule array. The iPhone profile remains self-contained because
Shadowrocket does not consume the Mihomo Rule Provider format directly.
"""

from __future__ import annotations

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent
IPHONE_RULES_FILE = ROOT / "rules" / "managed.rules"
MAC_TEMPLATE = ROOT / "src" / "auto-proxy-v3.template.js"
IPHONE_TEMPLATE = ROOT / "src" / "shadowrocket.template.conf"
MAC_OUTPUT = ROOT / "mac" / "auto-proxy-v3.js"
IPHONE_OUTPUT = ROOT / "iphone" / "shadowrocket.conf"
DNS_CONFIG_FILE = ROOT / "config" / "dns_config.yaml"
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
    """Identify a routing rule by matcher type and matcher value."""
    parts = rule.split(",")
    if len(parts) < 2:
        return rule
    return parts[0].upper() + "," + parts[1].lower()


def unique_entries(entries: list[str]) -> list[str]:
    """Remove duplicate matchers and redundant bundled sections."""
    result: list[str] = []
    seen: set[str] = set()
    duplicate_count = 0
    skipped_sections: list[str] = []
    skip_section = False
    for entry in entries:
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


def render_static_template(path: Path) -> str:
    """Render a static template without injecting rule data."""
    text = path.read_text(encoding="utf-8")
    if "__MANAGED_RULES__" in text:
        raise ValueError(f"{path}: obsolete managed-rule marker remains")
    return text.rstrip() + "\n"


def build() -> None:
    if not DNS_CONFIG_FILE.is_file():
        raise FileNotFoundError(
            f"{DNS_CONFIG_FILE}: managed Clash Verge DNS config is missing"
        )

    iphone_entries = unique_entries(source_entries(IPHONE_RULES_FILE))
    iphone_text = "\n".join(iphone_entries).rstrip() + "\n"

    MAC_OUTPUT.write_text(render_static_template(MAC_TEMPLATE), encoding="utf-8")
    iphone_template = IPHONE_TEMPLATE.read_text(encoding="utf-8")
    if "__MANAGED_RULES__" not in iphone_template:
        raise ValueError(f"{IPHONE_TEMPLATE}: missing iPhone rule marker")
    IPHONE_OUTPUT.write_text(
        iphone_template.replace("__MANAGED_RULES__", iphone_text.rstrip()),
        encoding="utf-8",
    )

    mac_text = MAC_OUTPUT.read_text(encoding="utf-8")
    if "__MANAGED_RULES__" in mac_text:
        raise ValueError(f"{MAC_OUTPUT}: obsolete managed-rule marker remains")
    iphone_count = sum(
        1 for entry in iphone_entries if entry and not entry.startswith("#")
    )
    print(f"Built Mac: {MAC_OUTPUT} (dynamic groups only)")
    print(f"Built iPhone: {IPHONE_OUTPUT} ({iphone_count} rules)")
    print(f"Managed DNS config: {DNS_CONFIG_FILE}")


if __name__ == "__main__":
    build()
