"""Read only generated artifacts from a successful main push."""
import json
import os
import re
import subprocess

FILES = {
    "clash": ("clash/merge.yaml", "clash/dns_config.yaml"),
    "shadowrocket": ("shadowrocket/shadowrocket-ruleset.conf",),
}


def fetch(repo, endpoint, raw=False):
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        raise ValueError("Invalid repository")
    cmd = ["gh", "api", "--hostname", "github.com", f"repos/{repo}/{endpoint}"]
    if raw:
        cmd += ["-H", "Accept: application/vnd.github.raw+json"]
    result = subprocess.run(cmd, capture_output=True, timeout=35,
                            env={**os.environ, "GH_PROMPT_DISABLED": "1"})
    if result.returncode:
        raise RuntimeError(f"GitHub request failed: {endpoint.split('?')[0]} (check gh auth status)")
    if len(result.stdout) > 2_000_000:
        raise ValueError("Unexpected GitHub response size")
    return result.stdout if raw else json.loads(result.stdout)


def head(repo):
    sha = fetch(repo, "commits/main")["sha"]
    if not re.fullmatch("[a-f0-9]{40}", sha):
        raise ValueError("Invalid main SHA")
    return sha


def approved(repo, sha=None):
    sha = sha or head(repo)
    query = f"actions/workflows/validate.yml/runs?event=push&branch=main&head_sha={sha}&per_page=1"
    runs = fetch(repo, query)["workflow_runs"]
    if not runs or runs[0]["status"] != "completed":
        return None
    run = runs[0]
    if (run["head_sha"], run["head_branch"], run["event"], run["conclusion"]) != (
            sha, "main", "push", "success"):
        raise RuntimeError(f"main CI not successful: {sha[:8]}")
    return sha


def download(repo, sha, target):
    return {path: fetch(repo, f"contents/{path}?ref={sha}", True)
            for path in FILES[target]}
