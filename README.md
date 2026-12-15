# Thunder Clash Pack v3 — Cross-platform rules

Edit the sources under `src/` and run `python build.py` to regenerate all
four files. Keep subscription credentials and concrete nodes in the active
client profiles.

| Source | Purpose |
|---|---|
| `src/shared/dns.yaml` | Direct and node resolvers for both clients, overseas resolvers for Clash |
| `src/shared/proxy-groups.yaml` | Region filters, group names, ordered members and automatic testing |
| `src/shared/routing.yaml` | Default exit and named domain suffix rules |
| `src/clash/` | Runtime, DNS template, rule providers and ordered Clash rules |
| `src/shadowrocket/` | Common profile template, offline rules and remote Rule-Sets |

Update raw URLs and local paths from `iphone/` to `shadowrocket/`, from
`mac/` to `clash/`, and from `config/dns_config.yaml` to `clash/dns_config.yaml`.

The explicit Mac groups remain available:

- `🇸🇬📌 SG-FIXED`: manually selected Singapore node for overseas non-Google AI and unmatched traffic
- `🛟 FALLBACK` handles unmatched traffic through `🇸🇬📌 SG-FIXED`. It is a manual selector with one upstream.
- `🤖 AI`: business policy for overseas non-Google AI with `🇸🇬📌 SG-FIXED` as its only upstream
- `🧩 PLATFORM`: Google (including Gemini), Meta, Microsoft and X platform services, through `🇺🇸📌 US-FIXED`
- IM, SOCIAL and MEDIA default to GLOBAL-AUTO with SG-FIXED and US-FIXED as manual alternatives.
- GLOBAL-AUTO tests eligible nodes every 300 seconds when in use, with 30 ms tolerance and a 3-second timeout.
- `🇺🇸📌 US-FIXED`: manually selected United States node for platform accounts
- Mainland-China video routes directly without an extra selector.
- iPhone retains `PROXY = select,🇸🇬📌 SG-FIXED` for legacy rules.

Mac resolves private names locally and mainland domains through AliDNS and
DNSPod directly. Other queries use Cloudflare with Google DNS fallback via SG-FIXED.
Both mobile profiles use AliDNS with DNSPod fallback for local lookups and
delegate proxied names to the selected node. Local IP rules use `no-resolve` so LAN and
China IP checks do not force a DNS query for a hostname. A mainland domain
missing from the direct lists may fall through to SG-FIXED, especially in
the offline profile. Both platforms use the two AliDNS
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
- `shadowrocket/shadowrocket.conf` — import into Shadowrocket as a local profile or
  use as the rule/group layer with the SSRDOG node subscription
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
   non-Google AI and unmatched traffic share this selection, saved by
   `profile.store-selected`.
   This group does not automatically switch on latency or failure; change it
   manually when needed. A provider can still change a node's public exit IP.
7. In `🇺🇸📌 US-FIXED`, manually select a concrete US node on each device.
   Platform traffic does not automatically fail over to Singapore; media keeps
   GLOBAL-AUTO. Reapply/import the generated profiles after updates.
8. Confirm that Google (including Gemini) uses `🧩 PLATFORM`, mainland AI
   uses `DIRECT`, overseas non-Google AI uses `🤖 AI`, and `MATCH` uses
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
`src/shared/proxy-groups.yaml`. The offline Shadowrocket profile appends
the legacy `PROXY` group. Its region is set by `legacy-proxy: sg` in
`src/shadowrocket/settings.yaml` and stays fixed when the default exit changes.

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
Rules are evaluated from top to bottom. Google takes priority over MEDIA for shared
YouTube domains such as googlevideo.com when matched by the Google rules. Keep AI, Google, social and media rules
above the broad direct Rule-Set. Broad advertising reject lists are
intentionally omitted because they can block legitimate business and
email-tracking links. The Mac final rule is `MATCH,🛟 FALLBACK`, so unmatched
traffic shares the manually selected Singapore node. After Google, Mac matches
`category-ai-cn` to `DIRECT` before the overseas AI rules. Both iPhone
profiles rely on general China rules for mainland AI.
Both mobile profiles use `FINAL,🛟 FALLBACK`. To change the unmatched
traffic exit independently of AI, edit `business.fallback.members` in
`src/shared/proxy-groups.yaml` and rebuild.
The rich profile removes its legacy GitHub domain overrides so those requests
can use the default exit. Other service rules and China/direct routing remain
unchanged. After importing either mobile profile, select a concrete Singapore
node in `🇸🇬📌 SG-FIXED`; select the same provider/node as Mac if you want both
devices to share an exit. Node selections are local to each device and are not
synchronized by these configuration files.

For iPhone, edit `src/shadowrocket/managed.rules`; it remains self-contained and is
rendered into Shadowrocket syntax by `build.py`. The rich profile keeps its
offline design, so the major mainland-video domain/IPv4 rules are embedded
alongside the Gemini-to-fixed-US override.

For the compact iPhone version, edit
`src/shadowrocket/ruleset.rules`. The compact profile matches Google before the MetaCubeX overseas AI set.
The build validates every remote
Rule-Set URL and confirms that each referenced policy group exists before
writing `shadowrocket/shadowrocket-ruleset.conf`.

Both profiles share `src/shadowrocket/profile.template.conf`. The builder removes
identical local rules, rejects conflicting duplicates and warns when a domain
is shadowed by an earlier suffix or keyword with another policy. CI treats
warnings as errors and checks generated files without rewriting them.
Remote URL checks are syntactic and do not fetch lists.
