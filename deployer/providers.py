"""Reconcile NetPrism's two HTTP rule providers without restarting Clash."""
import subprocess

from . import github
from .clash import Clash, api, parse
from .storage import atomic, digest, load, save

LISTS = {"business": "Business.list", "china-partners": "ChinaPartners.list"}


def expected_lists(root, repo, sha, dry):
    # main is polled frequently. Fetch each immutable source only once per SHA.
    path = root / "provider-baseline.json"
    cache = load(path)
    if cache.get("repo") == repo and cache.get("sha") == sha and set(cache["lists"]) == set(LISTS):
        return cache["lists"]
    lists = {}
    for name, filename in LISTS.items():
        data = github.fetch(repo, f"contents/rules/{filename}?ref={sha}", True)
        lines = [s.strip() for s in data.decode("utf-8-sig").splitlines()
                 if s.strip() and not s.lstrip().startswith(("#", ";", "//"))]
        if not lines or not all(line.startswith(("DOMAIN,", "DOMAIN-SUFFIX,")) for line in lines):
            raise RuntimeError(f"{name}: invalid or empty source")
        lists[name] = {"count": len(lines), "hash": digest(data)}
    if not dry:
        save(path, {"repo": repo, "sha": sha, "lists": lists})
    return lists


def refresh(runtime, name, cache, expected, repo, sha):
    # A moving Raw URL may lag behind the approved commit. Never install stale bytes.
    url = runtime["rule-providers"][name]["url"]
    data = subprocess.run(
        ["curl", "-qfsS", "--max-time", "20", "--max-filesize", "2000000", url],
        capture_output=True, timeout=25, check=True,
    ).stdout
    if digest(data) != expected["hash"] or github.head(repo) != sha:
        raise RuntimeError("Raw and approved main differ; retry next poll")
    before = cache.read_bytes() if cache.exists() else None
    api(runtime, f"/providers/rules/{name}", {})
    count = api(runtime, "/providers/rules")["providers"][name]["ruleCount"]
    if count != expected["count"]:
        raise RuntimeError(f"loaded {count}/{expected['count']}; retry next poll")
    # Some successful reloads leave the old HTTP cache on disk. Repair only
    # an unchanged cache, never replace a concurrent write or follow a symlink.
    after = cache.read_bytes() if cache.exists() else None
    if after != data:
        if after != before or cache.parent.is_symlink() or github.head(repo) != sha:
            raise RuntimeError("cache or main changed during refresh; retry next poll")
        atomic(cache, data)
    if digest(cache.read_bytes()) != expected["hash"]:
        raise RuntimeError("cache verification failed")


def reconcile(root, cfg, sha, dry=False):
    repo = cfg["repository"]
    client = Clash(cfg)
    runtime = parse(client.runtime.read_bytes())
    providers = runtime.get("rule-providers", {})
    for name, filename in LISTS.items():
        provider = providers.get(name, {})
        url = f"https://raw.githubusercontent.com/{repo}/main/rules/{filename}"
        if provider.get("url") != url or provider.get("path") != f"./ruleset/{name}.list":
            raise RuntimeError(f"{name}: unexpected active provider, check selected profile")
    expected = expected_lists(root, repo, sha, dry)
    try:
        active = api(runtime, "/providers/rules")["providers"]
    except (FileNotFoundError, ConnectionRefusedError):
        return ["providers: waiting for Mihomo"]
    reports, errors = [], []
    for name, source in expected.items():
        cache = client.directory / "ruleset" / f"{name}.list"

        try:
            if name not in active:
                raise RuntimeError("provider not loaded")
            if cache.is_symlink() or cache.parent.is_symlink():
                raise RuntimeError("refusing symlinked cache")
            count = active[name]["ruleCount"]
            same = cache.is_file() and digest(cache.read_bytes()) == source["hash"]
            if same and count == source["count"]:
                status = "verified"
            elif dry:
                status = "would refresh"
            else:
                refresh(runtime, name, cache, source, repo, sha)
                count = source["count"]
                status = "updated"
            reports.append(f"{name}: {status} {count}/{source['count']}")
        except Exception as exc:
            detail = str(exc) if type(exc) is RuntimeError else type(exc).__name__
            errors.append(f"{name}: {detail}")
    if errors:
        raise RuntimeError("; ".join(reports + errors))
    return reports
