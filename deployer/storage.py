import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import time

HOME = Path.home() / "Library/Application Support/ThunderClashPack"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def atomic(path, data):
    if path.is_symlink():
        raise ValueError(f"Refusing symlink: {path.name}")
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        staged = Path(temp) / "staged"
        staged.write_bytes(data)
        staged.chmod(0o600)
        os.replace(staged, path)


def save(path, data):
    atomic(path, json.dumps(data, ensure_ascii=False, indent=2).encode())


def load(path):
    return json.loads(path.read_bytes()) if path.exists() else {}


@contextlib.contextmanager
def lock(root, wait=False):
    with (root / "deploy.lock").open("a") as file:
        fcntl.flock(file, fcntl.LOCK_EX if wait else fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def snapshot(root, target, files, previous):
    folder = root / "backups" / target / str(time.time_ns())
    folder.mkdir(parents=True, mode=0o700)
    for name, data in files.items():
        atomic(folder / name, data)
    save(folder / "state.json", previous)
    return folder


def history(root, target):
    return sorted((p for p in (root / "backups" / target).glob("*")
                   if p.name.isdigit() and (p / "complete").exists()), reverse=True)


def complete(root, target, folder, keep):
    (folder / "complete").touch()
    for stale in history(root, target)[keep:]:
        shutil.rmtree(stale)


def maintain_logs(root, days=30, limit=1024 * 1024):
    """Keep recent events and bound stderr without replacing launchd's open file."""
    from datetime import datetime

    events = root / "deploy.log"
    if events.is_file() and not events.is_symlink():
        cutoff = time.time() - days * 86400
        kept = []
        for line in events.read_bytes().splitlines(keepends=True):
            try:
                when = datetime.fromisoformat(json.loads(line)["time"]).timestamp()
            except (ValueError, KeyError, TypeError):
                continue
            if when >= cutoff:
                kept.append(line)
        if sum(map(len, kept)) != events.stat().st_size:
            atomic(events, b"".join(kept))
    errors = root / "agent-error.log"
    if errors.is_file() and not errors.is_symlink() and errors.stat().st_size > limit:
        with errors.open("r+b") as stream:
            stream.seek(-limit, os.SEEK_END)
            atomic(root / "agent-error.log.1", stream.read())
            stream.truncate(0)
