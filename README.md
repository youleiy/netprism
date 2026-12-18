# NetPrism — Cross-platform rules

**[中文使用指南 · Mac Clash Verge Rev 与 iPhone Shadowrocket](docs/user-guide.md)**

Edit the sources under `src/` and `rules/` and run `python build.py` to regenerate all
three files. Keep subscription credentials and concrete nodes in the active
client profiles.

| Source | Purpose |
|---|---|
| `src/shared/dns.yaml` | Direct and node resolvers for both clients, overseas resolvers for Clash |
| `src/shared/proxy-groups.yaml` | Region filters, group names, ordered members and automatic testing |
| `rules/ChinaPartners.list` | Chinese partner domains routed DIRECT on both clients |
| `rules/Business.list` | E-signature services, MMP platforms, AppLovin and Unity Ads routed through PLATFORM on both clients |
| `src/shared/routing.yaml` | Default exit and named domain suffix rules |
| `src/clash/` | Runtime, DNS template, rule providers and ordered Clash rules |
| `src/shadowrocket/` | Profile template, local exceptions and remote Rule-Sets |

Both clients load the two lists directly from GitHub Raw. Use
`DOMAIN-SUFFIX,example.com` for a domain and its subdomains or
`DOMAIN,host.example.com` for a single host. Merge changes to
`main`. Clash refreshes both providers hourly. Shadowrocket uses the same URLs
as RULE-SETs. ChinaPartners takes priority over Business.

Update raw URLs and local paths from `iphone/` to `shadowrocket/`, from
`mac/` to `clash/`, and from `config/dns_config.yaml` to `clash/dns_config.yaml`.

Both clients share six groups.

- `🇸🇬📌 SG-FIXED`: manually selected Singapore node for overseas AI outside PLATFORM and, by default, unmatched traffic
- `🛟 FALLBACK` handles unmatched traffic through `🇸🇬📌 SG-FIXED` by default. Select `🌍 GLOBAL-AUTO` or `🇺🇸📌 US-FIXED` manually to change that exit.
- `🤖 AI`: business policy for overseas AI outside PLATFORM with `🇸🇬📌 SG-FIXED` as its only upstream
- `🧩 PLATFORM`: Google (including Gemini), Meta, TikTok, LinkedIn, Microsoft and X platform services, through `🇺🇸📌 US-FIXED`
- GLOBAL-AUTO tests eligible nodes every 300 seconds when in use, with 30 ms tolerance and a 3-second timeout.
- `🇺🇸📌 US-FIXED`: manually selected United States node for platform accounts
- Mainland-China video routes directly without an extra selector.

Mac resolves private names locally and mainland domains through AliDNS and
DNSPod directly. Other queries use Cloudflare with Google DNS fallback via SG-FIXED.
Shadowrocket uses AliDNS with DNSPod fallback for local lookups and
delegates proxied names to the selected node. Local IP rules use `no-resolve` so LAN and
China IP checks do not force a DNS query for a hostname. A mainland domain
missing from the direct lists may fall through to FALLBACK. Both platforms use the two AliDNS
IP endpoints for node hostnames. LAN suffixes use system DNS.

## Build

Use Python 3.10+ and install PyYAML in a virtual environment.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python build.py
python -W error build.py --check
python -m unittest discover -s tests
```

The generated files are:

- `clash/dns_config.yaml` — per-subscription DNS Override
- `clash/merge.yaml` — apply as the active Clash Verge Rev/Mihomo merge overlay
- `shadowrocket/shadowrocket-ruleset.conf` — compact Shadowrocket profile backed by
  maintained remote Rule-Sets, including the mainland-video aggregate (DIRECT)

Merge supplies the complete proxy group list. Leave the default script in place.

## Mac setup order

1. Add the SSRDOG/12VPX profile to Clash Verge Rev.
2. In Clash Verge Rev 2.5.5+'s TUN settings, select the `mixed` stack, select Native DNS mode, and set
   DNS Hijack to `any:53,tcp://any:53`. These fields are managed by the app;
   values written by Merge or Script are discarded when the corresponding UI
   setting is populated.
3. Open the subscription's DNS Override, paste `clash/dns_config.yaml` into
   Advanced, and enable the switch. Clash Verge saves this setting separately
   for each subscription.
4. Apply the generated `clash/merge.yaml` as the profile's Merge overlay. It
   contains runtime parameters followed by the automatic, region and business groups,
   Rule Providers, and Mac rules; it intentionally does not contain `dns:`.
5. Activate the profile with the default global script.
6. In `🇸🇬📌 SG-FIXED`, manually select a concrete Singapore node. Overseas
   AI outside PLATFORM and, by default, unmatched traffic share this selection, saved by
   `profile.store-selected`.
   This group does not automatically switch on latency or failure; change it
   manually when needed. A provider can still change a node's public exit IP.
7. In `🇺🇸📌 US-FIXED`, manually select a concrete US node on each device.
   Changing FALLBACK does not change AI or PLATFORM. Reapply the generated profiles after updates.
8. Confirm that Google (including Gemini) uses `🧩 PLATFORM`, mainland AI
   uses `DIRECT`, overseas AI outside PLATFORM uses `🤖 AI`, and `MATCH` uses
   `🛟 FALLBACK`.


## Maintaining the builder

`build.py` checks or writes the complete set of outputs. Each client registers
an `outputs(shared)` function in `builder/__init__.py`. It returns a mapping
from file paths to validated text. The builder renders every client before
writing any files and rejects duplicate output paths.

- `builder/config.py` loads shared YAML and checks its schema.
- `builder/validation.py` defines supported rule types and validates networks,
  targets, provider references, duplicate matches and domain precedence.
- `builder/clash.py` and `builder/shadowrocket.py` handle client syntax.
  Extend the supported rule types and tests when adding new matchers.

CI checks generated files and runs tests on Python 3.10, 3.12 and 3.14 for
pull requests and pushes to main.

## Editing rules

Both clients show the automatic group first, followed by regions and then
business groups in their YAML declaration order. Change that order in
`src/shared/proxy-groups.yaml`.

Edit `src/clash/group-settings.yaml` for node inclusion, exclusion, empty
fallback, lazy testing and failure limits. In `src/shared/dns.yaml`,
`proxy-server: *bootstrap` reuses the bootstrap list. Replace the alias with
a list to use separate node resolvers. Shadowrocket only reads the direct
and node resolvers.


Use group IDs such as `@ai` in rule targets and `@default` for the final
exit. The first entry in a business group's `members` is its default.
`timeout-seconds` is converted to milliseconds for Clash.

To share a suffix, define a key and a pair of domain and policy ID in
`src/shared/routing.yaml`. Insert `@suffix:docusign` (or your new key) at
the intended priority in each relevant rule file. For Clash, use a list
item such as `- @suffix:docusign`. These files are build templates.
Defining a suffix alone does not add it to every client.

Edit `src/clash/runtime.yaml` for runtime settings, `src/clash/dns.template.yaml`
for Fake-IP and `src/clash/merge-policy.yaml` for providers and routing.
Rules are evaluated from top to bottom. Both clients evaluate all PLATFORM rules before AI.
Gemini and Meta AI use PLATFORM. ChatGPT and Claude use AI. Both clients use only
`category-ai-!cn` for AI. Mainland services rely on ChinaPartners and the
general direct rules. Mainland video is direct.

Unmatched traffic uses FALLBACK through MATCH on Clash and FINAL on Shadowrocket.
Edit `business.fallback.members` in `src/shared/proxy-groups.yaml` to change
the choices or default order. Select the same Singapore and US nodes on
both devices if you want matching exits. Selections are local to each device.

Edit `src/shadowrocket/profile.template.conf` and `src/shadowrocket/ruleset.rules`
for Shadowrocket. Keep local IP ranges and custom direct
domains before the first remote Rule-Set. MetaCubeX `private.list` routes
`localhost`, `.local`, `.lan`, `.home.arpa` and other private domains directly. The builder checks URLs and group references,
removes identical local rules, rejects conflicting duplicates and warns when a domain
is shadowed by an earlier suffix or keyword with another policy. CI treats
warnings as errors and checks generated files without rewriting them.
Remote URL checks are syntactic and do not fetch lists.

## Optional macOS deployment

The per-user LaunchAgent checks GitHub every five minutes while logged in.
It requires the GitHub CLI authenticated to github.com, a working Python
environment with PyYAML, Clash Verge Rev in service mode and a local
Shadowrocket iCloud folder. No Git checkout, credentials or executable
updates are downloaded by the agent. It fetches the three generated profiles and the two NetPrism lists for
the exact main SHA after its validate.yml push run succeeds.

Agent 1.2.0+ compares Mihomo's active rule counts and the SHA-256 of each
managed cache with the approved lists on every Clash poll, even when the
profile is unchanged. Only mismatches trigger a provider refresh. If the
kernel reports the expected count but leaves the old cache untouched, the
agent atomically persists the verified Raw bytes. A failed refresh retries
next poll without rolling back a working profile. Third-party lists retain
their own schedules. Run `python deploy.py --check --target clash` for a
read-only preview or `python deploy.py --target clash` to sync now.
`--status` shows the last poll. Profile rollback does not pin remote lists.

Before installing, verify the paths in `automation/deploy.yaml`. The first
installation adopts existing profiles only if Merge, the managed DNS values
and the highest SR-vN.conf match the checkout. Deployment stays pending until
main matches this baseline.

```bash
python deploy.py --install
python deploy.py --status
python deploy.py --check
python deploy.py --dry-run --target clash
python deploy.py --target shadowrocket
python deploy.py --rollback --target clash
python deploy.py --resume --target clash
python deploy.py --uninstall
```

Run without options to sync both clients once. Rollback restores the last
successful deployment's predecessor and pauses that client until --resume.
For Shadowrocket this publishes a new numbered copy of the old profile.
Import and select it on the phone. Existing iCloud files and databases are
never overwritten. Keep the latest numbered .conf available locally.

Clash restarts only on a content change, which briefly interrupts connections.
If closed, it waits for a future poll after launch. The local adapter preserves
Verge fields, uses its top-level hosts map and leaves cache-algorithm and
fallback-lazy-query to the app because this version does not persist them.
A Mihomo preflight checks the candidate. Failed restarts trigger restoration
of the previous overlays. The agent verifies rules, groups, resolvers, mode,
TUN and existing selector choices where the selected node remains available.
Local changes block deployment except for DNS edits on a new main commit.
The agent compares local DNS with the previous and incoming managed fields.
It preserves local-only keys, treats lists as a unit and stops on conflicting
edits. For older installations it verifies the previous DNS by hash before
using it as a baseline. Do not edit app databases.

Settings, state, a private snapshot of the deployment program, logs and ten
completed backups per client live in
`~/Library/Application Support/ThunderClashPack/`. Edit the local deploy.yaml
to change settings. Reinstall for interval or program changes. Uninstall
removes the job and retains data. macOS may request permission for iCloud,
notifications or automation of Clash Verge. Check --status and agent-error.log
if access is denied. Notifications are best effort on changes or new failures.

### Agent maintenance

Run `python deploy.py --status` to compare installed and checkout versions,
deployment commits and local files. Use `python deploy.py --doctor` for
read-only environment checks. Run `python deploy.py --upgrade` from a reviewed
checkout to replace the installed agent while keeping settings and state.
Profile updates never install program code. The agent retains three releases,
30 days of deployment logs and one rotated copy of the 1 MiB error log.

A rejected Clash preflight or failed restart verification blocks automatic
retries of that commit. Fix the cause and run
`python deploy.py --retry --target clash` or wait for a new validated commit.
A closed app or temporary network failure can retry on the next poll.

### Shadowrocket rule health

The independent GitHub Actions workflow runs Mondays at 09:17 Singapore time
and supports manual runs. Run `python rule_health.py` locally to check remote
list availability, syntax, rule counts and sample domain matches against
`automation/rule-health.yaml`. The same run checks that every rule in the upstream
`openai.list` and `anthropic.list` appears verbatim in `category-ai-!cn.list`,
including regular expressions. Missing entries or unavailable sources fail the
check. Review upstream changes before updating the
expected counts or overlaps. These checks do not gate deployment or test
routing on the phone.

## Copyright

Copyright © 2026 youleiy. All rights reserved.

This notice covers original NetPrism content. Third-party projects and rule
sets remain subject to their respective licenses.
