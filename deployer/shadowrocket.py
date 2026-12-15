"""Publish an importable file. Never write to an app database."""
import ctypes
import os
from pathlib import Path
import sys
import tempfile
from .storage import digest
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
        validate_profile(value, Path(PROFILE))
        sections = set(re.findall(r"(?m)^\[(.*)\]$", value))
        if sections != {"General", "Proxy Group", "Rule", "Host", "URL Rewrite"}:
            raise ValueError("Unexpected Shadowrocket sections")
        return {PROFILE: data}

    def apply(self, desired, before):
        if before != self.current():
            raise RuntimeError("iCloud profile changed during deployment")
        version = max(self.versions().values(), default=0) + 1
        path = self.directory / f"SR-v{version}.conf"
        with tempfile.TemporaryDirectory(dir=self.directory, prefix=".publish-") as stage:
            temp = Path(stage) / "profile.tmp"
            with temp.open("xb") as stream:
                stream.write(desired[PROFILE])
                stream.flush()
                os.fsync(stream.fileno())
            if digest(temp.read_bytes()) != digest(desired[PROFILE]):
                raise RuntimeError("iCloud staging verification failed")
            if before != self.current():
                raise RuntimeError("iCloud profile changed during staging")
            publish_exclusive(temp, path)
        return path.name


def publish_exclusive(temp, path):
    """Publish on the same volume without clobbering a concurrent writer."""
    if sys.platform == "darwin":
        rename = ctypes.CDLL(None, use_errno=True).renamex_np
        rename.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
        rename_excl = 0x00000004  # Darwin sys/stdio.h
        if rename(os.fsencode(temp), os.fsencode(path), rename_excl):
            err = ctypes.get_errno()
            raise OSError(err, os.strerror(err), str(path))
    else:
        os.link(temp, path)
