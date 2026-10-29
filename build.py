#!/usr/bin/env python3
"""Build the Mac Merge, cleanup script and iPhone Shadowrocket profiles.

Mac runtime settings and routing policy are maintained separately, then merged
into ``mac/merge.yaml``. DNS remains a separate per-subscription Clash Verge
override. The generated Mac JavaScript is intentionally tiny and only removes
subscription-provided proxy groups. The iPhone profile remains self-contained
and is built from ``rules/managed.rules``. A second compact iPhone profile
delegates service matching to remote Shadowrocket Rule-Sets.
"""

from __future__ import annotations

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent
IPHONE_RULES_FILE = ROOT / "rules" / "managed.rules"
MAC_RUNTIME = ROOT / "config" / "runtime_config.yaml"
MAC_POLICY = ROOT / "src" / "merge-policy.yaml"
MAC_TEMPLATE = ROOT / "src" / "auto-proxy-v3.template.js"
IPHONE_TEMPLATE = ROOT / "src" / "shadowrocket.template.conf"
IPHONE_RULESET_TEMPLATE = ROOT / "src" / "shadowrocket-ruleset.template.conf"
MAC_MERGE_OUTPUT = ROOT / "mac" / "merge.yaml"
MAC_OUTPUT = ROOT / "mac" / "auto-proxy-v3.js"
IPHONE_OUTPUT = ROOT / "iphone" / "shadowrocket.conf"
IPHONE_RULESET_OUTPUT = ROOT / "iphone" / "shadowrocket-ruleset.conf"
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


def render_template(template_path: Path) -> str:
    return template_path.read_text(encoding="utf-8").rstrip() + "\n"


def validate_shadowrocket_ruleset(path: Path) -> int:
    """Validate remote Rule-Set references and their policy targets."""
    section = ""
    policies = {"DIRECT", "REJECT", "REJECT-DROP", "PROXY"}
    rule_sets = 0
    final_rules = 0
    seen_urls: set[str] = set()

    for line_number, raw in enumerate(read_source_lines(path), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line
            continue

        if section == "[Proxy Group]":
            if "=" not in line:
                raise ValueError(
                    f"{path}:{line_number}: invalid proxy group: {line}"
                )
            name = line.split("=", 1)[0].strip()
            if not name:
                raise ValueError(f"{path}:{line_number}: empty proxy group name")
            policies.add(name)
            continue

        if section != "[Rule]":
            continue

        parts = [part.strip() for part in line.split(",")]
        kind = parts[0].upper()
        if kind == "RULE-SET":
            if len(parts) != 3 or not parts[1].startswith(("http://", "https://")):
                raise ValueError(
                    f"{path}:{line_number}: invalid remote RULE-SET: {line}"
                )
            if parts[1] in seen_urls:
                raise ValueError(
                    f"{path}:{line_number}: duplicate Rule-Set URL: {parts[1]}"
                )
            seen_urls.add(parts[1])
            target = parts[2]
            rule_sets += 1
        elif kind in {"FINAL", "MATCH"}:
            if len(parts) != 2:
                raise ValueError(f"{path}:{line_number}: invalid final rule: {line}")
            target = parts[1]
            final_rules += 1
        else:
            if len(parts) < 3:
                raise ValueError(f"{path}:{line_number}: invalid rule: {line}")
            target = parts[2]

        if target not in policies:
            raise ValueError(
                f"{path}:{line_number}: unknown policy target '{target}'"
            )

    if rule_sets == 0:
        raise ValueError(f"{path}: no remote RULE-SET entries found")
    if final_rules != 1:
        raise ValueError(f"{path}: expected exactly one FINAL/MATCH rule")
    return rule_sets


def top_level_keys(path: Path) -> set[str]:
    """Return top-level YAML keys for a lightweight merge conflict check."""
    keys: set[str] = set()
    for line_number, raw in enumerate(read_source_lines(path), start=1):
        if not raw or raw.startswith((" ", "\t", "#", "---")):
            continue
        match = re.match(r"^([A-Za-z0-9_-]+):(?:\s|$)", raw)
        if not match:
            raise ValueError(
                f"{path}:{line_number}: invalid top-level YAML line: {raw}"
            )
        key = match.group(1)
        if key in keys:
            raise ValueError(f"{path}:{line_number}: duplicate top-level key: {key}")
        keys.add(key)
    return keys


def build_mac_merge() -> str:
    """Combine runtime settings and policy without duplicate top-level keys."""
    overlap = top_level_keys(MAC_RUNTIME) & top_level_keys(MAC_POLICY)
    if overlap:
        names = ", ".join(sorted(overlap))
        raise ValueError(f"Mac Merge sources define duplicate keys: {names}")
    runtime = render_template(MAC_RUNTIME).rstrip()
    policy = render_template(MAC_POLICY).rstrip()
    return runtime + "\n\n" + policy + "\n"


def build() -> None:
    iphone_entries = unique_entries(source_entries(IPHONE_RULES_FILE))
    iphone = [
        entry for entry in iphone_entries if entry and not entry.startswith("#")
    ]
    iphone_text = "\n".join(iphone_entries).rstrip()
    iphone_ruleset_text = render_template(IPHONE_RULESET_TEMPLATE)
    ruleset_count = validate_shadowrocket_ruleset(IPHONE_RULESET_TEMPLATE)

    MAC_MERGE_OUTPUT.write_text(build_mac_merge(), encoding="utf-8")
    MAC_OUTPUT.write_text(render_template(MAC_TEMPLATE), encoding="utf-8")
    IPHONE_OUTPUT.write_text(
        render_template(IPHONE_TEMPLATE).replace(
            "__MANAGED_RULES__", iphone_text
        ),
        encoding="utf-8",
    )
    IPHONE_RULESET_OUTPUT.write_text(iphone_ruleset_text, encoding="utf-8")

    print(f"Built Mac Merge: {MAC_MERGE_OUTPUT}")
    print(f"Built Mac cleanup script: {MAC_OUTPUT}")
    print(f"Built iPhone: {IPHONE_OUTPUT} ({len(iphone)} rules)")
    print(
        f"Built iPhone Rule-Set: {IPHONE_RULESET_OUTPUT} "
        f"({ruleset_count} remote sets)"
    )


if __name__ == "__main__":
    build()
