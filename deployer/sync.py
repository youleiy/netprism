"""Per-target state, conflict detection, rollback and deployment."""
from datetime import datetime
import subprocess
import shutil
from pathlib import Path
import yaml

from . import github, providers
from .clash import Clash, DNS, RejectedRelease, managed_dns, parse
from .shadowrocket import Shadowrocket
from .storage import complete, digest, history, load, save, snapshot

CLIENTS = {"clash": Clash, "shadowrocket": Shadowrocket}


def settings(root):
    data = yaml.safe_load((root / "deploy.yaml").read_bytes())
    for name in ("clash", "shadowrocket", "app"):
        data[name] = Path(data[name]).expanduser()
    if data["keep"] < 1 or data["interval"] < 60:
        raise ValueError("Invalid retention or interval")
    return data


def hashes(files):
    return {name: digest(data) for name, data in files.items()}


def baseline(root, cfg, checkout):
    """Adopt matching installed files only. Do not deploy older main on first poll."""
    state = load(root / "state.json")
    for name, cls in CLIENTS.items():
        if name in state:
            continue
        client = cls(cfg)
        current = client.current()
        source = {path: (checkout / path).read_bytes() for path in github.FILES[name]}
        desired = client.prepare(source, current)
        if desired != current:
            raise RuntimeError(f"{name}: local profile differs from checkout, refusing to adopt")
        state[name] = {"local": hashes(current), "source": hashes(source), "sha": None}
        if name == "clash":
            state[name]["managed_dns"] = managed_dns(parse(source["clash/dns_config.yaml"]))
    save(root / "state.json", state)


def previous_dns(repo, old, source):
    """Upgrade hash-only v1 state using its verified immutable DNS artifact."""
    if "managed_dns" in old:
        return old["managed_dns"]
    key = "clash/dns_config.yaml"
    data = source[key]
    if digest(data) != old["source"][key]:
        data = github.fetch(repo, f"contents/{key}?ref={old['sha']}", True)
    if digest(data) != old["source"][key]:
        raise RuntimeError("Cannot verify previous DNS baseline")
    return managed_dns(parse(data))



def deploy(root, cfg, target, sha, dry=False, rollback=False, resume=False):
    client = CLIENTS[target](cfg)
    path = root / "state.json"
    state = load(path)
    old = state[target]
    if old.get("paused") and not (resume or rollback):
        return "paused after rollback"
    current = client.current()
    drift = {key for key, value in hashes(current).items() if old["local"].get(key) != value}
    if set(current) != set(old["local"]) or (drift and (rollback or drift != {DNS} or sha == old["sha"])):
        raise RuntimeError(f"{target}: local changes detected, deployment blocked")
    if not rollback and sha == old.get("failed_sha") and not resume:
        return f"blocked failed version {sha[:8]}; use --retry"
    if rollback:
        backups = history(root, target)
        if not backups:
            raise RuntimeError(f"{target}: no completed backup")
        folder = backups[0]
        record = load(folder / "state.json")
        desired = {key: (folder / key).read_bytes() for key in current}
        if hashes(desired) != record["local"]:
            raise RuntimeError("Backup verification failed")
        record["paused"] = True
    else:
        if sha == old["sha"] and not resume:
            return "unchanged"
        source = github.download(cfg["repository"], sha, target)
        fingerprint = hashes(source)
        if old["sha"] is None and fingerprint != old["source"]:
            return "waiting for main to match installed baseline"
        record = {"sha": sha, "source": fingerprint}
        if target == "clash":
            previous = previous_dns(cfg["repository"], old, source)
            desired = client.prepare(source, current, previous)
            record["managed_dns"] = managed_dns(parse(source["clash/dns_config.yaml"]))
        else:
            desired = client.prepare(source, current)
        record["local"] = hashes(desired)
    if dry:
        return "would update" if desired != current else "unchanged"
    if desired == current:
        state[target] = record
        save(path, state)
        return "unchanged"
    if not rollback and github.fetch(cfg["repository"], "commits/main")["sha"] != sha:
        raise RuntimeError("main moved; retry next poll")
    backup = snapshot(root, target, current, {**old, "local": hashes(current)})
    try:
        result = client.apply(desired, current)
    except Exception as exc:
        if isinstance(exc, RejectedRelease) and not rollback:
            count = old.get("failure_count", 0) if old.get("failed_sha") == sha else 0
            old.update(failed_sha=sha, failure_count=count + 1,
                       failed_at=datetime.now().astimezone().isoformat(timespec="seconds"),
                       failure_reason=str(exc))
            save(path, state)
        if client.current() == current:
            # An unsuccessful attempt with unchanged files needs no extra snapshot.
            shutil.rmtree(backup)
        raise
    actual = client.current()
    if target == "clash":
        # Verge may reformat DNS YAML on startup.
        record["local"] = hashes(actual)
    elif actual != desired:
        raise RuntimeError("Unexpected iCloud version")
    state[target] = record
    save(path, state)
    complete(root, target, backup, cfg["keep"])
    return ("rolled back" if rollback else "updated") + (f" {result}" if result else "")


def notify(message):
    script = 'on run argv\ndisplay notification (item 1 of argv) with title "Thunder Clash Pack"\nend run'
    subprocess.run(["/usr/bin/osascript", "-e", script, message], capture_output=True, timeout=10)


def sync(root, targets, dry=False, rollback=False, resume=False):
    cfg = settings(root)
    reports, errors = [], []
    sha = None
    if not rollback:
        repo = cfg["repository"]
        sha = github.head(repo)
        state = load(root / "state.json")
        needs_ci = resume or any(
            not state[t].get("paused") and sha not in (state[t]["sha"], state[t].get("failed_sha"))
            for t in targets
        )
        if needs_ci and not github.approved(repo, sha):
            return ["waiting for main CI"]
    for target in targets:
        try:
            result = deploy(root, cfg, target, sha, dry, rollback, resume)
            reports.append(f"{target}: {result}")
            if target == "clash" and not rollback and result in ("unchanged", "updated", "would update"):
                reports.extend(providers.reconcile(root, cfg, sha, dry))
        except Exception as exc:
            # Never log configuration text, credentials, or subprocess output.
            detail = str(exc) if type(exc) in (RuntimeError, RejectedRelease) else type(exc).__name__
            errors.append(f"{target}: {detail}")
    if errors:
        raise RuntimeError("; ".join(reports + errors))
    return reports
