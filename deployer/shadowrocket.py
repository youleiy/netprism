"""Publish an importable file. Never write to an app database."""
from pathlib import Path
import re
from builder.shadowrocket import validate_profile

PROFILE = "profile.conf"


class Shadowrocket:
    def __init__(self, settings):
        self.directory = settings["shadowrocket"]

    def versions(self):
        if not self.directory.is_dir():
            raise RuntimeError("Shadowrocket iCloud folder unavailable")
        return {p: int(m[1]) for p in self.directory.iterdir()
                if (m := re.fullmatch(r"SR-v(\d+)\.(?:conf|db)", p.name, re.I))}

    def latest(self):
        versions = self.versions()
        if not versions:
            return None
        version = max(versions.values())
        path = self.directory / f"SR-v{version}.conf"
        if not path.is_file() or path.is_symlink():
            raise RuntimeError("Latest iCloud config is unavailable")
        return path

    def current(self):
        path = self.latest()
        return {PROFILE: path.read_bytes()} if path else {}

    def prepare(self, source, current):
        data = source["shadowrocket/shadowrocket-ruleset.conf"]
        value = data.decode()
        validate_profile(value, Path(PROFILE), True)
        sections = set(re.findall(r"(?m)^\[(.*)\]$", value))
        if sections != {"General", "Proxy Group", "Rule", "Host", "URL Rewrite"}:
            raise ValueError("Unexpected Shadowrocket sections")
        return {PROFILE: data}

    def apply(self, desired, before):
        if before != self.current():
            raise RuntimeError("iCloud profile changed during deployment")
        version = max(self.versions().values(), default=0) + 1
        path = self.directory / f"SR-v{version}.conf"
        with path.open("xb") as stream:
            try:
                stream.write(desired[PROFILE])
                stream.flush()
                if path.read_bytes() != desired[PROFILE]:
                    raise RuntimeError("iCloud copy verification failed")
            except Exception:
                path.unlink(missing_ok=True)
                raise
        return path.name
