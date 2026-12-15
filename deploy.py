#!/usr/bin/env python3
"""Local macOS sync for Thunder Clash Pack."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import sys

# The installed LaunchAgent runs in isolated mode with private local dependencies.
if sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from deployer import VERSION, agent, diagnostics
from deployer.storage import HOME, load, lock, maintain_logs, save
from deployer.sync import CLIENTS, notify, sync


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    for flag in ("install", "upgrade", "uninstall", "doctor", "status", "retry", "rollback", "resume", "scheduled"):
        group.add_argument("--" + flag, action="store_true")
    group.add_argument("--check", "--dry-run", dest="dry", action="store_true")
    parser.add_argument("--target", choices=CLIENTS)
    parser.add_argument("--version", action="version", version=f"Thunder Clash Pack sync {VERSION}")
    args = parser.parse_args()
    if args.rollback and not args.target:
        parser.error("--rollback requires --target clash or --target shadowrocket")
    os.umask(0o077)
    if args.status:
        diagnostics.status(HOME)
        return 0
    if args.doctor:
        return int(not diagnostics.doctor(HOME))
    if args.upgrade and not agent.PLIST.exists():
        parser.error("Use --install for first installation")
    if args.retry and not args.target:
        parser.error("--retry requires --target")
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    with lock(HOME, wait=args.scheduled):
        if args.install or args.upgrade:
            agent.install(HOME, Path(__file__).resolve().parent)
            return 0
        if args.uninstall:
            agent.uninstall()
            return 0
        if not (HOME / "state.json").exists():
            parser.error("Install the sync agent first")
        if args.retry and not load(HOME / "state.json")[args.target].get("failed_sha"):
            parser.error("No failed version to retry")
        if not args.dry:
            maintain_logs(HOME)
        failed = False
        try:
            reports = sync(HOME, [args.target] if args.target else CLIENTS,
                           args.dry, args.rollback, args.resume or args.retry)
            message = "; ".join(reports)
        except Exception as exc:
            failed = True
            message = str(exc) if type(exc) is RuntimeError else type(exc).__name__
        if not args.scheduled:
            print(message)
        if not args.dry:
            path = HOME / "last-run.json"
            previous = load(path)
            summary = {"time": datetime.now().astimezone().isoformat(timespec="seconds"),
                       "message": message, "failed": failed}
            save(path, summary)
            changed = ": updated" in message or ": rolled back" in message
            if changed or (failed and previous.get("message") != message):
                with (HOME / "deploy.log").open("a") as log:
                    print(json.dumps(summary, ensure_ascii=False), file=log)
                notify(message)
        return int(failed)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BlockingIOError:
        if "--scheduled" not in sys.argv:
            sys.exit("Another deployment is running")
