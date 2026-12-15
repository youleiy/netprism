"""Validation for the rule syntax supported by this project."""

from graphlib import CycleError, TopologicalSorter
import ipaddress
import warnings
from urllib.parse import urlsplit

COMMON_TYPES = {"DOMAIN", "DOMAIN-KEYWORD", "DOMAIN-SUFFIX", "IP-CIDR", "IP-CIDR6",
                "IP-ASN", "GEOIP", "RULE-SET"}
CLASH_TYPES = COMMON_TYPES | {"GEOSITE", "PROCESS-NAME"}
MOBILE_TYPES = COMMON_TYPES | {"USER-AGENT"}


def validate_url(url, location):
    if not isinstance(url, str) or any(c.isspace() for c in url):
        raise ValueError(f"{location}: expected URL")
    parsed = urlsplit(url)
    if (parsed.scheme not in {"https", "http"} or not parsed.hostname
            or parsed.port == 0 or parsed.username is not None):
        raise ValueError(f"{location}: invalid URL {url}")


def parse_rule(line, kinds, location):
    if not isinstance(line, str):
        raise ValueError(f"{location}: expected a rule string")
    parts = [part.strip() for part in line.split(",")]
    if (not all(parts) or parts[0] not in kinds or len(parts) < 3
            or parts[3:] not in ([], ["no-resolve"])):
        raise ValueError(f"{location}: invalid or unsupported rule {line}")
    kind, value = parts[:2]
    if len(parts) == 4 and kind not in {"IP-CIDR", "IP-CIDR6", "IP-ASN", "GEOIP", "RULE-SET"}:
        raise ValueError(f"{location}: unexpected no-resolve for {kind}")
    if kind in {"IP-CIDR", "IP-CIDR6"}:
        try:
            network = ipaddress.ip_network(value)
        except ValueError as exc:
            raise ValueError(f"{location}: {exc}") from exc
        if "/" not in value or network.version != (6 if kind == "IP-CIDR6" else 4):
            raise ValueError(f"{location}: invalid {kind} network {value}")
        value = str(network)
    return kind, value, parts[2:]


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


def validate_graph(graph, builtins):
    for name, members in graph.items():
        for member in members:
            if member not in graph and member not in builtins:
                raise ValueError(f"{name}: unknown group member {member}")
    try:
        TopologicalSorter(graph).prepare()
    except CycleError as exc:
        raise ValueError("Cyclic proxy groups: " + " -> ".join(exc.args[1])) from exc


def validate_clash(config, dns, default):
    graph = {}
    for group in config["proxy-groups"]:
        name = group["name"]
        if name in graph or name in {"DIRECT", "REJECT"}:
            raise ValueError(f"Duplicate or reserved group: {name}")
        members = group.get("proxies", [])
        if not members and not (group.get("include-all") or group.get("use")):
            raise ValueError(f"No candidates for {name}")
        graph[name] = members
    validate_graph(graph, {"DIRECT", "REJECT"})
    targets = {g["name"] for g in config["proxy-groups"]} | {"DIRECT", "REJECT"}
    resolvers = dns["dns"]
    lists = [resolvers[key] for key in ("nameserver", "fallback", "proxy-server-nameserver")]
    for servers in [*lists, *resolvers["nameserver-policy"].values()]:
        for server in servers:
            if server != "system" and server.partition("#")[2] not in targets:
                raise ValueError(f"Unknown DNS policy in {server}")
    rules = config["rules"]
    if not rules or rules[-1] != "MATCH," + default:
        raise ValueError("Missing Clash default rule")
    seen, keywords = {}, {}
    for index, rule in enumerate(rules[:-1], 1):
        loc = f"Clash rule {index}"
        kind, value, action = parse_rule(rule, CLASH_TYPES, loc)
        if action[0] not in targets:
            raise ValueError(f"{loc}: unknown policy in {rule}")
        if kind == "RULE-SET" and value not in config["rule-providers"]:
            raise ValueError(f"{loc}: unknown provider {value}")
        if duplicate_rule(kind, value, action, loc, seen, keywords):
            raise ValueError(f"{loc}: duplicate rule {rule}")
