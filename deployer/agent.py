"""Install a private snapshot so branch switches cannot change scheduled code."""
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile

import yaml

from .storage import atomic
from .sync import baseline, settings

LABEL = "com.thunder.clash-pack.sync"
PLIST = Path.home() / "Library/LaunchAgents" / (LABEL + ".plist")
DOMAIN = f"gui/{os.getuid()}"


def loaded():
    return subprocess.run(["/bin/launchctl", "print", f"{DOMAIN}/{LABEL}"],
                          capture_output=True).returncode == 0


def unload():
    if loaded():
        subprocess.run(["/bin/launchctl", "bootout", f"{DOMAIN}/{LABEL}"], check=True)


def install(root, checkout):
    if sys.platform != "darwin":
        raise RuntimeError("Installation requires macOS")
    gh = shutil.which("gh")
    if not gh:
        raise RuntimeError("Install GitHub CLI and run gh auth login")
    config = root / "deploy.yaml"
    if not config.exists():
        atomic(config, (checkout / "automation/deploy.yaml").read_bytes())
    cfg = settings(root)
    baseline(root, cfg, checkout)
    python = Path(gh).parent / f"python{sys.version_info.major}.{sys.version_info.minor}"
    if not python.exists():
        python = Path(sys.executable).resolve()
    releases = root / "releases"
    releases.mkdir(exist_ok=True)
    release = Path(tempfile.mkdtemp(dir=releases))
    for folder in ("builder", "deployer"):
        shutil.copytree(checkout / folder, release / folder, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copyfile(checkout / "deploy.py", release / "deploy.py")
    shutil.copytree(Path(yaml.__file__).parent, release / "yaml",
                    ignore=shutil.ignore_patterns("__pycache__", "*.so"))
    command = [str(python), "-I", "-B", str(release / "deploy.py")]
    subprocess.run(command + ["--version"], check=True)
    plist = {
        "Label": LABEL, "ProgramArguments": command + ["--scheduled"],
        "RunAtLoad": True, "StartInterval": cfg["interval"],
        "EnvironmentVariables": {"PATH": f"{Path(gh).parent}:/usr/bin:/bin:/usr/sbin:/sbin"},
        "ProcessType": "Background", "ExitTimeOut": 120,
        "StandardErrorPath": str(root / "agent-error.log"),
    }
    PLIST.parent.mkdir(exist_ok=True)
    previous = PLIST.read_bytes() if PLIST.exists() else None
    unload()
    try:
        atomic(PLIST, plistlib.dumps(plist))
        subprocess.run(["/bin/launchctl", "bootstrap", DOMAIN, PLIST], check=True)
    except Exception:
        if previous:
            atomic(PLIST, previous)
            subprocess.run(["/bin/launchctl", "bootstrap", DOMAIN, PLIST], check=True)
        else:
            PLIST.unlink(missing_ok=True)
        raise
    print(f"Installed {LABEL}, interval {cfg['interval']}s")


def uninstall():
    unload()
    PLIST.unlink(missing_ok=True)
    print("LaunchAgent removed; local settings, state and backups retained")
