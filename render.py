"""Render client-specific syntax from shared resolver, group and routing data."""

import re


def fill(template, **fields):
    for name, value in fields.items():
        token = f"__{name}__"
        if template.count(token) != 1:
            raise ValueError(f"Expected one {token}")
        template = template.replace(token, value)
    if re.search(r"__[A-Z0-9_]+__", template):
        raise ValueError("Unresolved template placeholder")
    return template


def quoted(value):
    return "'" + value.replace("'", "''") + "'"


def yaml_list(values, indent):
    return "\n".join(" " * indent + "- " + quoted(v) for v in values)


class Shared:
    def __init__(self, groups, routing, dns):
        self.auto = groups["auto"]
        self.regions = groups["regions"]
        self.business = groups["business"]
        self.dns = dns
        self.suffixes = routing["suffixes"]
        self.names = {"auto": self.auto["name"]}
        for key, group in [*self.regions.items(), *self.business.items()]:
            if key in self.names or key == "default" or group["name"] in self.names.values():
                raise ValueError(f"Duplicate or reserved group: {key}")
            self.names[key] = group["name"]
        self.names["default"] = self.policy(routing["default"])
        for key, (domain, target) in self.suffixes.items():
            if not re.fullmatch(r"[\w-]+", key) or not re.fullmatch(r"[\w-]+(?:\.[\w-]+)*", domain):
                raise ValueError(f"Invalid shared suffix: {key} = {domain}")
            self.policy(target)
        for group in self.business.values():
            if not group["members"] or not set(group["members"]) <= {"auto", *self.regions}:
                raise ValueError(f"Invalid members for {group['name']}")

    def policy(self, key):
        if key == "DIRECT":
            return key
        if key not in self.names:
            raise ValueError(f"Unknown shared policy: {key}")
        return self.names[key]

    def rules(self, text):
        def suffix(match):
            if match[1] not in self.suffixes:
                raise ValueError(f"Unknown shared suffix: {match[1]}")
            domain, target = self.suffixes[match[1]]
            return f"DOMAIN-SUFFIX,{domain},{self.policy(target)}"

        text = re.sub(r"(?m)@suffix:([\w-]+)$", suffix, text)
        return re.sub(r"(?m)(?<=,)@([\w-]+)(?=,|$)", lambda m: self.policy(m[1]), text)

    def clash_dns(self, template):
        nodes = self.dns["proxy-server"]
        overseas = self.dns["overseas"]
        via = self.policy(overseas["via"])
        return fill(
            template,
            BOOTSTRAP=yaml_list(nodes, 4),
            NODES=yaml_list([v + "#DIRECT" for v in nodes], 4),
            PRIMARY=yaml_list([overseas["primary"] + "#" + via], 4),
            FALLBACK=yaml_list([overseas["fallback"] + "#" + via], 4),
            DIRECT=yaml_list([v + "#DIRECT" for v in self.dns["direct"]], 6),
        )

    def mobile_dns(self):
        primary, *fallback = self.dns["direct"]
        lines = [f"dns-server = {primary}"]
        if fallback:
            lines.append("fallback-dns-server = " + ",".join(fallback))
        lines.append("proxy-dns-server = " + ",".join(self.dns["proxy-server"]))
        return "\n".join(lines)

    def clash_groups(self):
        auto = self.auto
        exclude = "(?i)(" + auto["exclude"] + ")"
        common = "    exclude-type: 'Direct|Reject|Compatible'"
        lines = [
            f"  - name: {quoted(auto['name'])}",
            "    type: url-test",
            "    include-all: true",
            common,
            f"    exclude-filter: {quoted(exclude)}",
            "    empty-fallback: REJECT",
            f"    url: {auto['url']}",
            f"    interval: {auto['interval']}",
            f"    tolerance: {auto['tolerance']}",
            "    lazy: true",
            f"    timeout: {auto['timeout-seconds'] * 1000}",
            "    max-failed-times: 2",
        ]
        for region in self.regions.values():
            lines.extend([
                "", f"  - name: {quoted(region['name'])}",
                "    type: select", "    include-all: true",
                f"    filter: {quoted(region['filter'])}",
                common, "    empty-fallback: REJECT",
            ])
        lines.extend(["", "  # Business groups; the first proxy is the default."])
        blocks = []
        for group in self.business.values():
            members = yaml_list([self.policy(k) for k in group["members"]], 6)
            blocks.append(f"  - name: {quoted(group['name'])}\n    type: select\n    proxies:\n{members}")
        return "\n".join(lines) + "\n" + "\n\n".join(blocks)

    def mobile_groups(self, compact):
        lines = [f"{g['name']} = select,policy-regex-filter={g['filter']}"
                 for g in reversed(self.regions.values())]
        auto = self.auto
        lines.append(
            f"{auto['name']} = url-test,interval={auto['interval']},tolerance={auto['tolerance']},"
            f"timeout={auto['timeout-seconds']},url={auto['url']},"
            f"policy-regex-filter=(?i)^(?!.*(DIRECT|REJECT|{auto['exclude']})).+$"
        )
        lines.append("")
        # Keep the existing selector order in Shadowrocket.
        order = dict.fromkeys(["ai", "platform", "im", "social", "media", *self.business])
        for key in order:
            if key in self.business:
                members = ",".join(self.policy(k) for k in self.business[key]["members"])
                lines.append(f"{self.policy(key)} = select,{members}")
        if not compact:
            lines.append(f"PROXY = select,{self.policy('default')}")
        return "\n".join(lines)
