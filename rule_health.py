"""Check live Shadowrocket dependencies without changing client profiles."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import ipaddress
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

from builder.config import ROOT, load_config, load_shared
from builder.shadowrocket import SHADOWROCKET_RULESET_OUTPUT
from builder.validation import validate_url


def fetch(url):
    validate_url(url, "Rule-Set")
    if urlsplit(url).hostname not in {"cdn.jsdelivr.net", "raw.githubusercontent.com"}:
        raise ValueError("Review new rule provider before fetching")
    data = subprocess.run(
        ["curl", "-q", "--proto", "=https", "-fsS", "--retry", "2",
         "--max-time", "25", "--max-filesize", "16000000", url],
        capture_output=True, timeout=90, check=True,
    ).stdout
    return data.decode("utf-8-sig")


class DomainIndex:
    def __init__(self):
        self.exact = set()
        self.suffix = set()
        self.keywords = set()
        self.regex = []

    def add(self, kind, value):
        if kind == "DOMAIN":
            self.exact.add(value.lower())
        elif kind == "DOMAIN-SUFFIX":
            self.suffix.add(value.lower())
        elif kind == "DOMAIN-KEYWORD":
            self.keywords.add(value.lower())
        elif kind == "DOMAIN-REGEX":
            self.regex.append(re.compile(value))

    def matches(self, host):
        labels = host.lower().split(".")
        return (host in self.exact
                or any(".".join(labels[i:]) in self.suffix for i in range(len(labels)))
                or any(k in host for k in self.keywords)
                or any(pattern.search(host) for pattern in self.regex))


def parse_list(content, expected):
    index = DomainIndex()
    total = 0
    for number, raw in enumerate(content.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith(("#", ";", "//")):
            continue
        kind, _, value = line.partition(",")
        if not value.strip():
            raise ValueError(f"empty rule at line {number}")
        if kind in {"IP-CIDR", "IP-CIDR6", "IP-ASN"}:
            address, _, flag = value.partition(",")
            if flag != "no-resolve":
                raise ValueError(f"missing no-resolve at line {number}")
            if kind == "IP-ASN":
                if not address.isdecimal():
                    raise ValueError(f"invalid ASN at line {number}")
            else:
                network = ipaddress.ip_network(address, strict=False)
                if kind == "IP-CIDR6" and network.version != 6:
                    raise ValueError(f"invalid IPv6 rule at line {number}")
        elif kind in {"DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD", "DOMAIN-REGEX"}:
            if kind != "DOMAIN-REGEX" and ("," in value or any(c.isspace() for c in value)):
                raise ValueError(f"invalid domain at line {number}")
            index.add(kind, value)
        elif kind not in {"USER-AGENT", "URL-REGEX"}:
            raise ValueError(f"unsupported rule type at line {number}")
        total += 1
    if not expected / 2 <= total <= 2 * expected:
        raise ValueError(f"unexpected rule count {total}, baseline {expected}")
    return index, total


def check_domains(ordered, default, spec, policy):
    errors = []
    for group, hosts in spec["domains"].items():
        for host in hosts:
            hits = [(name, target) for name, target, index in ordered if index.matches(host)]
            first = hits[0][1] if hits else default
            extra = {target for _, target in hits if target != first}
            allowed = {policy(k) for k in spec.get("overlaps", {}).get(host, [])}
            if first != policy(group) or extra - allowed:
                errors.append(f"{host}: expected {policy(group)}, got {first}, matches {hits}")
    return errors


def main():
    spec = load_config(ROOT / "automation/rule-health.yaml")
    shared = load_shared()
    if shared.business_url:
        spec["counts"]["Business.list"] = len(shared.business_rules)
    profile = SHADOWROCKET_RULESET_OUTPUT.read_text(encoding="utf-8")
    rules = profile.split("[Rule]")[1].split("[Host]")[0]
    ordered, errors = [], []
    remote = set()
    default = None
    with ThreadPoolExecutor(max_workers=4) as pool:
        for line in rules.splitlines():
            if not line or line.startswith("#"):
                continue
            kind, value, *rest = line.split(",")
            if kind == "FINAL":
                default = value
            elif kind == "RULE-SET":
                name = Path(urlsplit(value).path).name
                remote.add(name)
                ordered.append((name, rest[0], pool.submit(fetch, value)))
            elif kind.startswith("DOMAIN"):
                index = DomainIndex()
                index.add(kind, value)
                ordered.append(("local", rest[0], index))
    if remote != set(spec["counts"]):
        errors.append(f"Update baselines for {remote ^ set(spec['counts'])}")
    ready = []
    for name, target, source in ordered:
        try:
            if name == "local":
                index = source
            else:
                index, total = parse_list(source.result(), spec["counts"][name])
                print(f"{name}: {total}")
            ready.append((name, target, index))
        except Exception as exc:
            errors.append(f"{name}: {exc}")
    if not errors:
        errors.extend(check_domains(ready, default, spec, shared.policy))
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"{len(remote)} lists and {sum(map(len, spec['domains'].values()))} domain checks passed")


if __name__ == "__main__":
    main()
