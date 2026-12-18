"""Generate the Clash Merge and DNS Override, preserving template comments."""

import re
from textwrap import indent

import yaml

from .config import ROOT, ConfigLoader, fields, fill, integer, load_config, text
from .validation import validate_clash

CLASH = ROOT / "src/clash"
CLASH_MERGE_OUTPUT = ROOT / "clash/merge.yaml"
CLASH_DNS_OUTPUT = ROOT / "clash/dns_config.yaml"


class ProfileDumper(yaml.SafeDumper):
    def increase_indent(self, flow=False, indentless=False):
        return super().increase_indent(flow, False)


def block(data):
    rendered = yaml.dump(data, Dumper=ProfileDumper, sort_keys=False,
                         allow_unicode=True, width=4096)
    return rendered.rstrip()


def fill_blocks(template, **blocks):
    """Indent each sequence to match its placeholder in the YAML template."""
    for name, value in blocks.items():
        line = re.search(rf"(?m)^( *)__{name}__$", template)
        if not line:
            raise ValueError(f"Missing YAML block {name}")
        blocks[name] = indent(value, line[1]).lstrip()
    return fill(template, **blocks)


def group_settings():
    settings = load_config(CLASH / "group-settings.yaml")
    fields(settings, {"common", "url-test"}, "group-settings")
    common, test = settings["common"], settings["url-test"]
    fields(common, {"include-all", "exclude-type", "empty-fallback"}, "common")
    fields(test, {"lazy", "max-failed-times"}, "url-test")
    if type(common["include-all"]) is not bool or type(test["lazy"]) is not bool:
        raise ValueError("include-all and lazy must be booleans")
    text(common["exclude-type"], "exclude-type")
    if common["empty-fallback"] not in ("DIRECT", "REJECT"):
        raise ValueError("Invalid empty-fallback")
    integer(test["max-failed-times"], "max-failed-times")
    return common, test


def clash_groups(shared):
    common, test = group_settings()
    auto = shared.auto
    groups = [{
        "name": auto["name"], "type": "url-test", **common,
        "exclude-filter": f"(?i)({auto['exclude']})",
        "url": auto["url"], "interval": auto["interval"],
        "tolerance": auto["tolerance"], "timeout": auto["timeout-seconds"] * 1000,
        **test,
    }]
    for region in shared.regions.values():
        groups.append({"name": region["name"], "type": "select", "filter": region["filter"], **common})
    business = [
        {"name": group["name"], "type": "select",
         "proxies": [shared.policy(key) for key in group["members"]]}
        for group in shared.business.values()
    ]
    return block(groups) + "\n\n# Business groups; the first proxy is the default.\n" + block(business)


def clash_dns(shared):
    dns = shared.dns
    overseas = dns["overseas"]
    via = shared.policy(overseas["via"])
    return fill_blocks(
        (CLASH / "dns.template.yaml").read_text(encoding="utf-8"),
        BOOTSTRAP=block(dns["bootstrap"]),
        NODES=block([v + "#DIRECT" for v in dns["proxy-server"]]),
        PRIMARY=block([overseas["primary"] + "#" + via]),
        FALLBACK=block([overseas["fallback"] + "#" + via]),
        DIRECT=block([v + "#DIRECT" for v in dns["direct"]]),
    )


def outputs(shared):
    runtime = (CLASH / "runtime.yaml").read_text(encoding="utf-8-sig").rstrip()
    policy = (CLASH / "merge-policy.yaml").read_text(encoding="utf-8")
    if shared.business_url:
        provider = f"""rule-providers:
  business:
    type: http
    behavior: classical
    format: text
    url: '{shared.business_url}'
    path: ./ruleset/business.list
    interval: 86400
"""
        policy = policy.replace("rule-providers:", provider, 1)
    merge = runtime + "\n\n" + fill_blocks(shared.rules(policy), GROUPS=clash_groups(shared))
    dns = clash_dns(shared)
    validate_clash(yaml.load(merge, Loader=ConfigLoader), yaml.load(dns, Loader=ConfigLoader),
                   shared.policy("default"))
    return {CLASH_MERGE_OUTPUT: merge, CLASH_DNS_OUTPUT: dns}
