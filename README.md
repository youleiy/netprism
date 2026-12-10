# Thunder Clash Pack v3 — Cross-platform rules

This repository uses a hybrid rule architecture. Mac runtime settings and
routing policy are kept in separate source files and combined by `build.py`;
DNS is maintained as a per-subscription Clash Verge override. The global
JavaScript is only a small cleanup pass for subscription-generated groups.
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
mac/auto-proxy-v3.js    ──> cleanup subscription-generated groups

rules/managed.rules     ──> build.py ──> iphone/shadowrocket.conf
src/shadowrocket-ruleset.template.conf ──> build.py
                                      └─> iphone/shadowrocket-ruleset.conf
```

The explicit Mac groups remain available:

- `📌 SG-FIXED`: manually selected Singapore node shared by Claude and unmatched traffic
- `🤖 AI`: Singapore-only fallback for ChatGPT and other non-Google, non-Claude AI rules
- `🧩 PLATFORM`: Google (including Gemini), Meta, Microsoft and X platform services, United States first
- `💬 IM`: instant messaging selector, Singapore first
- `🌐 SOCIAL`: social media selector, Singapore first
- `🎬 MEDIA`: video/music media selector, United States first
- `SG`: Singapore URL-test group
- `Tokyo`: Japan/Tokyo URL-test group
- `US`: United States URL-test group
- `🀄 HMT`: Hong Kong and Taiwan region selector
- `📺 CN-MEDIA`: mainland-China video selector, direct by default
- `📺 HMT-MEDIA`: Hong Kong/Macao/Taiwan entertainment selector
- `GLOBAL-AUTO`: all-node URL-test group
- Mac maps legacy `PROXY` rule targets directly to `GLOBAL-AUTO`; no extra
  compatibility group is created.
- iPhone keeps `PROXY = select,GLOBAL-AUTO` because Shadowrocket still uses the
  original policy name in the rich rule list.

## Build

From this directory run:

```bash
python3 build.py
```

The generated files are:

- `mac/merge.yaml` — apply as the active Clash Verge Rev/Mihomo merge overlay
- `mac/auto-proxy-v3.js` — paste into Clash Verge Rev's global script
- `iphone/shadowrocket.conf` — import into Shadowrocket as a local profile or
  use as the rule/group layer with the SSRDOG node subscription
- `iphone/shadowrocket-ruleset.conf` — compact Shadowrocket profile backed by
  maintained remote Rule-Sets; it mirrors the Mac HMT and mainland-video
  selectors

The Mac build combines the version-controlled runtime and policy sources, then
emits a small cleanup script. It keeps Merge-owned region groups
(`include-all: true`) and selectors that reference them, then removes other
subscription-generated groups. If Merge was not applied, the script aborts
instead of deleting every group. The iPhone output preserves the full rich
list.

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
5. Paste `mac/auto-proxy-v3.js` into the global script and activate the
   profile.
6. In `📌 SG-FIXED`, manually select a concrete Singapore node. Claude and
   unmatched traffic share this selection, saved by `profile.store-selected`.
   This group does not automatically switch on latency or failure; change it
   manually when needed. A provider can still change a node's public exit IP.
7. In the final configuration, confirm that Claude and `MATCH` use
   `📌 SG-FIXED`, `🤖 AI` still points to the automatic Singapore group,
   `🧩 PLATFORM` is used for Google/platform services, and the remaining
   `RULE-SET` entries are loaded.

If the script reports a missing provider, the Merge overlay was not applied
to the active profile. Apply it first, then reactivate the profile.

## Editing rules

For Mac runtime settings, edit `config/runtime_config.yaml`; for DNS/Fake-IP,
edit `config/dns_config.yaml`. For proxy groups, Rule Providers and routing
rules, edit `src/merge-policy.yaml`. Prefer `GEOSITE` and `RULE-SET` entries
for maintained categories; only keep explicit domain rules for verified local
exceptions such as `infinitynewtab.com` and the ZVO API.
Rules are evaluated from top to bottom. Keep AI, Google, social and media rules
above the broad direct Rule-Set. Broad advertising reject lists are
intentionally omitted because they can block legitimate business and
email-tracking links. The Mac final rule is `MATCH,📌 SG-FIXED`, so unmatched
traffic shares Claude's manually selected Singapore node. Existing known-service
and China/direct rules retain their routing and take precedence over this
fallback. No GitHub-specific rule is added. Both iPhone profiles also route Claude and `FINAL` through `📌 SG-FIXED`.
The rich profile removes its legacy GitHub domain overrides so those requests
can use the default exit. Other service rules and China/direct routing remain
unchanged. After importing either mobile profile, select a concrete Singapore
node in `📌 SG-FIXED`; select the same provider/node as Mac if you want both
devices to share an exit. Node selections are local to each device and are not
synchronized by these configuration files.

For iPhone, edit `rules/managed.rules`; it remains self-contained and is
rendered into Shadowrocket syntax by `build.py`. The rich profile keeps its
offline design, so the major mainland-video domain/IPv4 rules are embedded
alongside the Gemini-to-US override.

For the compact iPhone version, edit
`src/shadowrocket-ruleset.template.conf`. The build validates every remote
Rule-Set URL and confirms that each referenced policy group exists before
writing `iphone/shadowrocket-ruleset.conf`. Its `🀄 HMT` and `📺 HMT-MEDIA`
groups mirror the Mac policy and are backed by maintained Bilibili, Bahamut,
HamiVideo, KKTV, TVB and ViuTV Rule-Sets.

The generated `mac/merge.yaml`, `mac/auto-proxy-v3.js` and iPhone profile
should not be edited by hand; regenerate them after source changes.

The iPhone build removes duplicate matcher keys with the first occurrence
winning and omits the later bundled `# Google` and `# ChatGPT` sections because
their rules are already represented by the curated blocks near the top. Mac
does not embed those broad sections; it delegates broad matching to the
auto-updated providers in `src/merge-policy.yaml`.
