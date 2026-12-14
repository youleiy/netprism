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

The outputs are:

```text
config/runtime_config.yaml ─┐
src/merge-policy.yaml      ─┴─> build.py ──> mac/merge.yaml

config/dns_config.yaml ───────> per-subscription DNS Override

rules/managed.rules     ──> build.py ──> iphone/shadowrocket.conf
src/shadowrocket-ruleset.template.conf ──> build.py
                                      └─> iphone/shadowrocket-ruleset.conf
```

The explicit Mac groups remain available:

- `📌 SG-FIXED`: manually selected Singapore node for overseas non-Google AI and unmatched traffic
- `🤖 AI`: business policy for overseas non-Google AI with `📌 SG-FIXED` as its only upstream
- `🧩 PLATFORM`: Google (including Gemini), Meta, Microsoft and X platform services, through `📌 US-FIXED`
- IM, SOCIAL and MEDIA default to GLOBAL-AUTO with SG-FIXED and US-FIXED as manual alternatives.
- GLOBAL-AUTO tests eligible nodes every 300 seconds when in use, with 50 ms tolerance.
- `📌 US-FIXED`: manually selected United States node for platform accounts
- Mainland-China video routes directly without an extra selector.
- iPhone retains `PROXY = select,📌 SG-FIXED` for legacy rules.

Both mobile profiles derive their primary, fallback and node DoH endpoints from
`config/dns_config.yaml`. The encoded proxy name requests SG-FIXED. Verify group
resolution on-device. Shadowrocket handles proxied domains separately and does
not import Mihomo Fake-IP settings. LAN suffixes use system DNS.

## Build

From this directory run:

```bash
python3 build.py
```

The generated files are:

- `mac/merge.yaml` — apply as the active Clash Verge Rev/Mihomo merge overlay
- `iphone/shadowrocket.conf` — import into Shadowrocket as a local profile or
  use as the rule/group layer with the SSRDOG node subscription
- `iphone/shadowrocket-ruleset.conf` — compact Shadowrocket profile backed by
  maintained remote Rule-Sets, including the mainland-video aggregate (DIRECT)

Merge supplies the complete proxy group list. Leave the default script in place.

## Mac setup order

1. Add the SSRDOG/12VPX profile to Clash Verge Rev.
2. In Clash Verge Rev 2.5.5+'s TUN settings, select the `mixed` stack and set
   DNS Hijack to `any:53,tcp://any:53`. These fields are managed by the app;
   values written by Merge or Script are discarded when the corresponding UI
   setting is populated.
3. Open the subscription's DNS Override, paste `config/dns_config.yaml` into
   Advanced, and enable the switch. Clash Verge saves this setting separately
   for each subscription.
4. Apply the generated `mac/merge.yaml` as the profile's Merge overlay. It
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
`src/shadowrocket-ruleset.template.conf`. The compact profile matches Google before the MetaCubeX overseas AI set.
The build validates every remote
Rule-Set URL and confirms that each referenced policy group exists before
writing `iphone/shadowrocket-ruleset.conf`.

The generated `mac/merge.yaml` and iPhone profiles
should not be edited by hand; regenerate them after source changes.

The iPhone build keeps the first occurrence of each matcher. Edit the active
Google and ChatGPT rules directly in `rules/managed.rules`. Mac uses GeoSite
categories and the rule providers defined in `src/merge-policy.yaml`.
