"""Clash Verge deployment. Only the two overlay files are managed."""
from copy import deepcopy
import http.client
import json
import os
import re
import socket
import subprocess
import tempfile
import time
from urllib.parse import quote

import yaml

from builder.config import ConfigLoader
from builder.validation import validate_clash
from .storage import atomic

MERGE = "Merge.yaml"
DNS = "dns_config.yaml"


def parse(data):
    result = yaml.load(data, Loader=ConfigLoader)
    if not isinstance(result, dict):
        raise ValueError("Expected a YAML mapping")
    return result


def adapt_dns(local, source):
    """Keep app-only fields, including the IPv6 range and geoip-code."""
    result = deepcopy(local)
    dns = deepcopy(source["dns"])
    # Verge stores hosts separately and does not persist these two Mihomo options.
    for key in ("fallback-lazy-query", "cache-algorithm"):
        dns.pop(key, None)
    hosts = dns.pop("hosts", {})
    if hosts:
        result["hosts"] = {**local.get("hosts", {}), **hosts}
    if "fallback-filter" in dns:
        dns["fallback-filter"] = {**local["dns"].get("fallback-filter", {}),
                                  **dns["fallback-filter"]}
    result["dns"].update(dns)
    return result


def api(runtime, path, body=None):
    client = http.client.HTTPConnection("localhost")
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(5)
        sock.connect(f"/var/run/clash-verge-service/users/{os.getuid()}/verge-mihomo.sock")
        client.sock = sock
        client.request("GET" if body is None else "PUT", path,
                       json.dumps(body) if body is not None else None,
                       {"Authorization": "Bearer " + runtime["secret"],
                        "Content-Type": "application/json"})
        response = client.getresponse()
        data = response.read()
        if response.status >= 300:
            raise RuntimeError(f"Mihomo API returned {response.status}")
        return json.loads(data) if data else None


def running():
    return subprocess.run(["/usr/bin/pgrep", "-x", "-u", str(os.getuid()), "clash-verge"],
                          stdout=subprocess.DEVNULL).returncode == 0


def quit_app():
    if not running():
        return
    subprocess.run(["/usr/bin/osascript", "-e", 'tell application "Clash Verge" to quit'],
                   check=True, timeout=20, capture_output=True)
    for _ in range(40):
        if not running():
            return
        time.sleep(.25)
    raise RuntimeError("Clash Verge did not quit")


class Clash:
    def __init__(self, settings):
        self.directory = settings["clash"]
        self.app = settings["app"]
        self.paths = {MERGE: self.directory / "profiles" / MERGE, DNS: self.directory / DNS}
        self.runtime = self.directory / "clash-verge.yaml"

    def current(self):
        return {k: p.read_bytes() for k, p in self.paths.items()}

    def prepare(self, source, current):
        merge = source["clash/merge.yaml"]
        overlay = parse(merge)
        # Reject unexpected controller, listener or subscription settings.
        if set(overlay) - set(parse(current[MERGE])):
            raise ValueError("New Merge keys require local review")
        for provider in overlay["rule-providers"].values():
            if not re.fullmatch(r"\./ruleset/[\w.-]+", provider["path"]):
                raise ValueError("Invalid rule provider path")
        dns = parse(source["clash/dns_config.yaml"])
        validate_clash(overlay, dns, overlay["rules"][-1].split(",")[-1])
        before = parse(current[DNS])
        after = adapt_dns(before, dns)
        return {MERGE: merge, DNS: current[DNS] if before == after else
                yaml.safe_dump(after, allow_unicode=True, sort_keys=False).encode()}

    def validate(self, files):
        runtime = parse(self.runtime.read_bytes())
        candidate = deepcopy(runtime)
        overlay = parse(files[MERGE])
        for key in ("tun", "profile", "rule-providers"):
            overlay[key] = {**runtime.get(key, {}), **overlay[key]}
        candidate.update(overlay)
        candidate.update(parse(files[DNS]))
        # PyYAML's YAML 1.1 resolver treats Mihomo's unquoted off as False.
        if candidate.get("find-process-mode") is False:
            candidate["find-process-mode"] = "off"
        kernel = self.app / "Contents/MacOS/verge-mihomo"
        with tempfile.NamedTemporaryFile(dir=self.directory, suffix=".yaml") as stream:
            stream.write(yaml.safe_dump(candidate, allow_unicode=True).encode())
            stream.flush()
            result = subprocess.run([kernel, "-t", "-d", self.directory, "-f", stream.name],
                                    capture_output=True, timeout=45)
            if result.returncode:
                raise RuntimeError("Mihomo rejected candidate configuration")
        return runtime

    def start_verify(self, files, selected, tun, mode):
        subprocess.run(["/usr/bin/open", "-g", self.app], check=True, timeout=15)
        overlay = parse(files[MERGE])
        for _ in range(30):
            time.sleep(1)
            try:
                runtime = parse(self.runtime.read_bytes())
                if any(runtime.get(k) != overlay[k] for k in ("proxy-groups", "rules")):
                    continue
                dns = parse(files[DNS])["dns"]
                if any(runtime["dns"].get(k) != dns[k] for k in
                       ("nameserver", "fallback", "proxy-server-nameserver", "nameserver-policy")):
                    continue
                settings = api(runtime, "/configs")
                groups = api(runtime, "/proxies")["proxies"]
                if settings["tun"]["enable"] != tun or settings["mode"] != mode:
                    continue
                if any(g["name"] not in groups for g in overlay["proxy-groups"]):
                    continue
                for key, node in selected.items():
                    if key in groups and groups[key]["now"] != node and node in groups[key]["all"]:
                        api(runtime, "/proxies/" + quote(key, safe=""), {"name": node})
                if any(k in groups and groups[k]["now"] != v and v in groups[k]["all"]
                       for k, v in selected.items()):
                    continue
                if api(runtime, "/rules")["rules"][-1]["proxy"] == overlay["rules"][-1].split(",")[-1]:
                    return
            except (OSError, KeyError, http.client.HTTPException, json.JSONDecodeError):
                continue
        raise RuntimeError("Clash runtime verification failed")

    def apply(self, desired, before):
        runtime = self.validate(desired)
        if not running():
            raise RuntimeError("Clash is closed; retry with Clash running")
        settings = api(runtime, "/configs")
        groups = api(runtime, "/proxies")["proxies"]
        selected = {k: v["now"] for k, v in groups.items()
                    if v["type"] == "Selector" and k != "GLOBAL"}
        args = selected, settings["tun"]["enable"], settings["mode"]
        changed = [k for k in self.paths if before[k] != desired[k]]
        written = []
        try:
            quit_app()
            if self.current() != before:
                raise RuntimeError("Overlay changed during shutdown")
            for k in changed:
                atomic(self.paths[k], desired[k])
                written.append(k)
            self.start_verify(desired, *args)
            actual = self.current()
            if any(parse(actual[k]) != parse(desired[k]) for k in desired):
                raise RuntimeError("Clash rewrote managed settings")
        except Exception:
            if written:
                quit_app()
                for k in written:
                    atomic(self.paths[k], before[k])
                self.start_verify(before, *args)
            elif not running():
                subprocess.run(["/usr/bin/open", "-g", self.app], check=True)
            raise
