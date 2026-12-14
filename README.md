# Thunder Clash Pack v3 — Cross-platform rules

This repository uses a hybrid rule architecture. Mac runtime settings and
routing policy are kept in separate source files and combined by `build.py`;
DNS is maintained as a per-subscription Clash Verge override. No custom global script is required.
iPhone keeps a self-contained Shadowrocket profile because its rule syntax is
different from Mihomo's YAML providers.

The Mac policy source follows a simple Mihomo layout: proxy source note,
`proxy-groups`, `rule-providers`, then `rules`. Runtime parameters are kept in
`config/runtime_config.yaml`; DNS/Fake-IP remains in
`config/dns_config.yaml`. Concrete proxy nodes and subscription credentials
stay in the active Clash profiles rather than being duplicated in the overlay.

Generated profiles are grouped by client. Update any raw subscription URLs or local paths from `iphone/` to `shadowrocket/` and from `mac/` to `clash/`.

```text
config/runtime_config.yaml ─┐
src/merge-policy.yaml      ─┴─> build.py ──> clash/merge.yaml

config/dns_config.yaml ───────> per-subscription DNS Override

rules/managed.rules     ──> build.py ──> shadowrocket/shadowrocket.conf
src/shadowrocket-ruleset.rules ──> build.py
                                      └─> shadowrocket/shadowrocket-ruleset.conf
```

The explicit Mac groups remain available:

- `📌 SG-FIXED`: manually selected Singapore node for overseas non-Google AI and unmatched traffic
- `🤖 AI`: business policy for overseas non-Google AI with `📌 SG-FIXED` as its only upstream
- `🧩 PLATFORM`: Google (including Gemini), Meta, Microsoft and X platform services, through `📌 US-FIXED`
- IM, SOCIAL and MEDIA default to GLOBAL-AUTO with SG-FIXED and US-FIXED as manual alternatives.
- GLOBAL-AUTO tests eligible nodes every 300 seconds when in use, with 30 ms tolerance and a 3-second timeout.
- `📌 US-FIXED`: manually selected United States node for platform accounts
- Mainland-China video routes directly without an extra selector.
- iPhone retains `PROXY = select,📌 SG-FIXED` for legacy rules.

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
3. Open the subscription's DNS Override, paste `config/dns_config.yaml` into
   Advanced, and enable the switch. Clash Verge saves this setting separately
   for each subscription.
4. Apply the generated `clash/merge.yaml` as the profile's Merge overlay. It
   contains runtime parameters followed by region groups, business groups,
   Rule Providers, and Mac rules; it intentionally does not contain `dns:`.
5. Activate the profile with the default global script.
6. In `📌 SG-FIXED`, manually select a concrete Singapore node. Overseas
   non-Google AI and unmatched traffic share this selection, saved by
   `profile.store-selected`.
   This group does not automatically switch on latency or failure; change it
   manually when needed. A provider can still change a node's public exit IP.
7. In `📌 US-FIXED`, manually select a concrete US node on each device.
   Platform traffic does not automatically fail over to Singapore; media keeps
   GLOBAL-AUTO. Reapply/import the generated profiles after updates.
8. Confirm that Google (including Gemini) uses `🧩 PLATFORM`, mainland AI
   uses `DIRECT`, overseas non-Google AI uses `🤖 AI`, and `MATCH` uses
   `📌 SG-FIXED`.


## Editing rules

For Mac runtime settings, edit `config/runtime_config.yaml`; for DNS/Fake-IP,
edit `config/dns_config.yaml`. For proxy groups, Rule Providers and routing
rules, edit `src/merge-policy.yaml`. Prefer `GEOSITE` and `RULE-SET` entries
for maintained categories; only keep explicit domain rules for verified local
exceptions such as `infinitynewtab.com` and the ZVO API.
Rules are evaluated from top to bottom. Google takes priority over MEDIA for shared
YouTube domains such as googlevideo.com when matched by the Google rules. Keep AI, Google, social and media rules
above the broad direct Rule-Set. Broad advertising reject lists are
intentionally omitted because they can block legitimate business and
email-tracking links. The Mac final rule is `MATCH,📌 SG-FIXED`, so unmatched
traffic shares the manually selected Singapore node. After Google, Mac matches
`category-ai-cn` to `DIRECT` before the overseas AI rules. Both iPhone
profiles rely on general China rules for mainland AI. Unmatched requests
use SG-FIXED. Both profiles use `🤖 AI` for overseas non-Google AI, and keep
`📌 SG-FIXED` for `FINAL`.
The rich profile removes its legacy GitHub domain overrides so those requests
can use the default exit. Other service rules and China/direct routing remain
unchanged. After importing either mobile profile, select a concrete Singapore
node in `📌 SG-FIXED`; select the same provider/node as Mac if you want both
devices to share an exit. Node selections are local to each device and are not
synchronized by these configuration files.

For iPhone, edit `rules/managed.rules`; it remains self-contained and is
rendered into Shadowrocket syntax by `build.py`. The rich profile keeps its
offline design, so the major mainland-video domain/IPv4 rules are embedded
alongside the Gemini-to-fixed-US override.

For the compact iPhone version, edit
`src/shadowrocket-ruleset.rules`. The compact profile matches Google before the MetaCubeX overseas AI set.
The build validates every remote
Rule-Set URL and confirms that each referenced policy group exists before
writing `shadowrocket/shadowrocket-ruleset.conf`.

The generated `clash/merge.yaml` and iPhone profiles
should not be edited by hand; regenerate them after source changes.

Both profiles share `src/shadowrocket.template.conf`. The builder removes
identical local rules, rejects conflicting duplicates and warns when a domain
is shadowed by an earlier suffix or keyword with another policy. CI treats
warnings as errors and checks generated files without rewriting them.
Remote URL checks are syntactic and do not fetch lists.

Edit the active
Google and ChatGPT rules directly in `rules/managed.rules`. Mac uses GeoSite
categories and the rule providers defined in `src/merge-policy.yaml`.
