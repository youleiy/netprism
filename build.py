#!/usr/bin/env python3
"""Build the Mac Mihomo script and iPhone Shadowrocket profiles.

Mac routing rules are maintained in mac/merge.yaml. The generated Mac
script creates dynamic proxy groups and performs the small amount of runtime
rule normalization needed after a subscription is loaded; static providers
and policy targets are validated here at build time. Two iPhone profiles are
generated: the existing self-contained profile for offline use, and a compact
profile that delegates service-domain maintenance to remote Rule-Sets.
"""

from __future__ import annotations

import re
import os
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
IPHONE_RULES_FILE = ROOT / "rules" / "managed.rules"
MAC_TEMPLATE = ROOT / "src" / "auto-proxy-v3.template.js"
IPHONE_TEMPLATE = ROOT / "src" / "shadowrocket.template.conf"
IPHONE_RULESET_TEMPLATE = ROOT / "src" / "shadowrocket-ruleset.template.conf"
MAC_OUTPUT = ROOT / "mac" / "auto-proxy-v3.js"
IPHONE_OUTPUT = ROOT / "iphone" / "shadowrocket.conf"
IPHONE_RULESET_OUTPUT = ROOT / "iphone" / "shadowrocket-ruleset.conf"
DNS_CONFIG_FILE = ROOT / "config" / "dns_config.yaml"
MAC_MERGE_FILE = ROOT / "mac" / "merge.yaml"
RULE_LINE = re.compile(r"^([A-Z][A-Z0-9-]*),(.*)$")
RULE_ITEM = re.compile(r"^\s*-\s+(.+?)\s*$")
TOP_LEVEL_KEY = re.compile(r"^[A-Za-z0-9_-]+:\s*$")
PROVIDER_KEY = re.compile(r"^  ([A-Za-z0-9_-]+):\s*$")

MAC_GROUPS = {
    "AI-STABLE",
    "SG",
    "Tokyo",
    "US",
    "US-STABLE",
    "GLOBAL-AUTO",
}
MAC_ACTIONS = {"DIRECT", "REJECT", "REJECT-DROP", "PASS"}
MAC_TARGETS = MAC_GROUPS | MAC_ACTIONS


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


def validate_shadowrocket_ruleset(path: Path) -> None:
    """Validate the compact iPhone profile's remote Rule-Set references."""
    lines = read_source_lines(path)
    section = ""
    rule_sets: list[tuple[int, str, str]] = []
    policies = {
        "AI-STABLE",
        "SG",
        "US",
        "US-STABLE",
        "GLOBAL-AUTO",
        "DIRECT",
        "REJECT",
    }
    seen_urls: set[str] = set()
    seen_matchers: set[str] = set()

    for line_number, raw in enumerate(lines, start=1):
        stripped = raw.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped
            continue
        if section != "[Rule]" or not stripped or stripped.startswith("#"):
            continue

        parts = [part.strip() for part in stripped.split(",")]
        kind = parts[0].upper() if parts else ""
        if kind == "RULE-SET":
            if len(parts) != 3 or not parts[1].startswith(("http://", "https://")):
                raise ValueError(
                    f"{path}:{line_number}: invalid remote RULE-SET: {stripped}"
                )
            if parts[2] not in policies:
                raise ValueError(
                    f"{path}:{line_number}: unknown Rule-Set policy '{parts[2]}'"
                )
            if parts[1] in seen_urls:
                raise ValueError(
                    f"{path}:{line_number}: duplicate Rule-Set URL: {parts[1]}"
                )
            seen_urls.add(parts[1])
            rule_sets.append((line_number, parts[1], parts[2]))
            continue

        if kind in {"MATCH", "FINAL"}:
            if len(parts) != 2 or parts[1] not in policies:
                raise ValueError(
                    f"{path}:{line_number}: invalid final rule: {stripped}"
                )
            continue

        if len(parts) >= 3:
            target = parts[2]
            if target not in policies:
                raise ValueError(
                    f"{path}:{line_number}: unknown policy '{target}'"
                )
            matcher = kind + "," + parts[1].lower()
            if matcher in seen_matchers:
                raise ValueError(
                    f"{path}:{line_number}: duplicate matcher {matcher}"
                )
            seen_matchers.add(matcher)

    if not rule_sets:
        raise ValueError(f"{path}: no remote RULE-SET entries found")
    print(f"Validated iPhone Rule-Set profile: {len(rule_sets)} remote sets")


def atomic_write_text(path: Path, text: str) -> None:
    """Replace a generated file without exposing a partially written file.

    Clash Verge watches profile/script files. A direct write briefly truncates
    the destination to zero bytes, which can trigger a failed validation while
    the build is still running. Writing beside the destination and replacing
    it only after the complete content is flushed avoids that race.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, path)
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise


def _strip_yaml_comment(value: str) -> str:
    """Remove a simple unquoted YAML comment from a scalar value."""
    value = value.strip()
    if value.startswith(("'", '"')) and value.endswith(value[0]):
        return value[1:-1]
    return value.split(" #", 1)[0].strip()


def validate_mac_merge(path: Path) -> None:
    """Validate static Merge policy before generating the global script.

    This intentionally uses a small parser instead of PyYAML: the build tool
    should work on a clean Python installation, and we only need to inspect the
    controlled `rule-providers` and `prepend-rules` sections. The JavaScript
    keeps only runtime cleanup for subscription-provided rules and groups,
    which are not available to this build step.
    """
    lines = read_source_lines(path)
    provider_names: set[str] = set()
    prepend_rules: list[tuple[int, str]] = []
    section = ""

    for line_number, raw in enumerate(lines, start=1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue

        if not raw.startswith((" ", "\t")) and TOP_LEVEL_KEY.match(stripped):
            section = stripped[:-1]
            continue

        if section == "rule-providers":
            provider_match = PROVIDER_KEY.match(raw)
            if provider_match:
                provider_names.add(provider_match.group(1))
        elif section == "prepend-rules":
            item_match = RULE_ITEM.match(raw)
            if item_match:
                rule = _strip_yaml_comment(item_match.group(1))
                if rule:
                    prepend_rules.append((line_number, rule))

    if not prepend_rules:
        raise ValueError(f"{path}: prepend-rules contains no routing rules")

    seen: dict[str, int] = {}
    catch_all_positions: list[int] = []
    for line_number, rule in prepend_rules:
        match = RULE_LINE.match(rule)
        if not match:
            raise ValueError(f"{path}:{line_number}: invalid routing rule: {rule}")

        parts = rule.split(",")
        kind = parts[0].upper()
        if kind in {"MATCH", "FINAL"}:
            catch_all_positions.append(line_number)
            continue

        if len(parts) < 3:
            raise ValueError(
                f"{path}:{line_number}: rule has no policy target: {rule}"
            )

        if kind == "RULE-SET" and parts[1].strip() not in provider_names:
            raise ValueError(
                f"{path}:{line_number}: unknown Rule Provider "
                f"'{parts[1].strip()}' in {rule}"
            )

        target = parts[2].strip()
        if target not in MAC_TARGETS:
            raise ValueError(
                f"{path}:{line_number}: unknown policy target '{target}' in {rule}"
            )

        key = rule_key(rule)
        if key in seen:
            raise ValueError(
                f"{path}:{line_number}: duplicate matcher {key}; "
                f"first declared at line {seen[key]}"
            )
        seen[key] = line_number

    if len(catch_all_positions) > 1:
        joined = ", ".join(str(line) for line in catch_all_positions)
        raise ValueError(f"{path}: multiple MATCH/FINAL rules at lines {joined}")
    if catch_all_positions and catch_all_positions[0] != prepend_rules[-1][0]:
        raise ValueError(
            f"{path}:{catch_all_positions[0]}: MATCH/FINAL must be the last "
            "prepend-rules entry"
        )

    print(
        f"Validated Mac Merge: {len(provider_names)} providers, "
        f"{len(prepend_rules)} static rules"
    )


def build() -> None:
    if not DNS_CONFIG_FILE.is_file():
        raise FileNotFoundError(
            f"{DNS_CONFIG_FILE}: managed Clash Verge DNS config is missing"
        )

    if not MAC_MERGE_FILE.is_file():
        raise FileNotFoundError(f"{MAC_MERGE_FILE}: Mac Merge file is missing")
    validate_mac_merge(MAC_MERGE_FILE)

    iphone_entries = unique_entries(source_entries(IPHONE_RULES_FILE))
    iphone_text = "\n".join(iphone_entries).rstrip() + "\n"

    atomic_write_text(MAC_OUTPUT, render_static_template(MAC_TEMPLATE))
    iphone_template = IPHONE_TEMPLATE.read_text(encoding="utf-8")
    if "__MANAGED_RULES__" not in iphone_template:
        raise ValueError(f"{IPHONE_TEMPLATE}: missing iPhone rule marker")
    atomic_write_text(
        IPHONE_OUTPUT,
        iphone_template.replace("__MANAGED_RULES__", iphone_text.rstrip()),
    )
    atomic_write_text(
        IPHONE_RULESET_OUTPUT,
        render_static_template(IPHONE_RULESET_TEMPLATE),
    )
    validate_shadowrocket_ruleset(IPHONE_RULESET_OUTPUT)

    mac_text = MAC_OUTPUT.read_text(encoding="utf-8")
    if "__MANAGED_RULES__" in mac_text:
        raise ValueError(f"{MAC_OUTPUT}: obsolete managed-rule marker remains")
    iphone_count = sum(
        1 for entry in iphone_entries if entry and not entry.startswith("#")
    )
    print(f"Built Mac: {MAC_OUTPUT} (dynamic groups only)")
    print(f"Built iPhone: {IPHONE_OUTPUT} ({iphone_count} rules)")
    print(f"Built iPhone Rule-Set profile: {IPHONE_RULESET_OUTPUT}")
    print(f"Managed DNS config: {DNS_CONFIG_FILE}")


if __name__ == "__main__":
    build()
