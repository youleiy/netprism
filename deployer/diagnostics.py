"""Read-only health and status reports. Never print subscriptions or node names."""
import os
import shutil

from . import VERSION, agent, github
from .clash import Clash, api, parse
from .shadowrocket import Shadowrocket
from .storage import history, load
from .sync import CLIENTS, hashes, settings


def status(root):
    installed = agent.installed_version()
    print("Agent:", "loaded" if agent.loaded() else "not loaded")
    print("Installed:", installed or "none", " Local code:", VERSION)
    if installed and installed != VERSION:
        print("Versions differ. Use --upgrade from a reviewed checkout.")
    if not (root / "deploy.yaml").exists():
        return
    cfg = settings(root)
    print("Interval:", cfg["interval"], "seconds")
    last = load(root / "last-run.json")
    print("Last check:", last.get("time", "never"), last.get("message", ""))
    for name, state in load(root / "state.json").items():
        print(f"\n{name}: {(state.get('sha') or 'pending')[:12]}  backups: {len(history(root, name))}")
        if state.get("paused"):
            print("  paused after rollback")
        if state.get("failed_sha"):
            print("  blocked:", state["failed_sha"][:12], state["failed_at"],
                  state["failure_reason"], "attempts:", state["failure_count"])
        try:
            client = CLIENTS[name](cfg)
            if name == "shadowrocket":
                latest = client.latest()
                print("  file:", latest.name if latest else "none")
            print("  files:", "match last deployment" if hashes(client.current()) == state["local"]
                  else "local changes")
        except (OSError, RuntimeError):
            print("  local files unavailable")


def doctor(root):
    cfg = settings(root)
    clash = Clash(cfg)
    mobile = Shadowrocket(cfg)
    checks = {
        "LaunchAgent loaded": agent.loaded,
        "GitHub CLI": lambda: shutil.which("gh"),
        "GitHub repository access": lambda: github.head(cfg["repository"]),
        "Mihomo executable": lambda: os.access(cfg["app"] / "Contents/MacOS/verge-mihomo", os.X_OK),
        "Mihomo controller": lambda: api(parse(clash.runtime.read_bytes()), "/version"),
        "Clash overlay access": lambda: all(os.access(p, os.R_OK) and os.access(p.parent, os.W_OK)
                                            for p in clash.paths.values()),
        "Shadowrocket iCloud": lambda: mobile.latest() and os.access(mobile.directory, os.W_OK),
    }
    ok = True
    for label, check in checks.items():
        try:
            passed = bool(check())
        except Exception:
            passed = False
        print("OK " if passed else "FAIL", label)
        ok &= passed
    return ok
