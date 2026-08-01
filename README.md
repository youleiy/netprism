# thunder-clash-pack

Cross-platform Clash Verge Rev and Shadowrocket configuration for Thunder.
Version 7 moves the Mac routing policy into the Merge overlay so the global
JavaScript stays small and only manages dynamic proxy groups.

## Architecture

The repository has one source of truth for each client:

- Mac static routing policy: mac/merge.yaml
- Mac DNS and Fake-IP settings: config/dns_config.yaml
- Mac dynamic groups: src/auto-proxy-v3.template.js, rendered to
  mac/auto-proxy-v3.js
- iPhone offline rules: rules/managed.rules, rendered to
  iphone/shadowrocket.conf
- iPhone compact Rule-Set profile: src/shadowrocket-ruleset.template.conf,
  rendered to iphone/shadowrocket-ruleset.conf
- iPhone offline profile template: src/shadowrocket.template.conf
- Build entry point: build.py

rules/mac-custom.rules is retained as a legacy reference only. It is not read
by build.py and should not be used as a second Mac rule source.

## Mac routing groups

The global script removes subscription-created groups and creates only these:

- AI-STABLE: Singapore-only fallback for ChatGPT, Claude and other AI traffic
- SG: Singapore manual selector
- Tokyo: Japan/Tokyo manual selector
- US: United States manual selector
- US-STABLE: United States-only fallback for account-related traffic
- GLOBAL-AUTO: all eligible nodes with URL testing

Regional SG, Tokyo and US groups are intentionally manual selectors. This
avoids needless IP changes. Only AI-STABLE, US-STABLE and GLOBAL-AUTO perform
automatic health or latency decisions.

All groups use fuzzy node-name filters and the same exclusion filter for
download, relay, transit, backup, traffic quota and metadata nodes. New
SSRDOG or 12VPX nodes are included when their names match the region patterns.

## Mac rule policy

Static rules live in mac/merge.yaml under prepend-rules:

- OpenAI, Anthropic and AI categories go to AI-STABLE.
- Google GeoSite traffic goes to US.
- WhatsApp, Instagram and Telegram domains/IP ranges go to SG.
- LinkedIn GeoSite traffic goes to SG for a consistent account/session region.
- Facebook, Instagram, X and Microsoft account traffic goes to US-STABLE.
- China GeoSite and China IP traffic go DIRECT.
- Apple, iCloud, private, LAN and application providers keep their dedicated
  actions.
- Unmatched traffic ends at MATCH,GLOBAL-AUTO.

Loyalsoldier Rule Providers are declared in mac/merge.yaml and downloaded by
Mihomo into its local ruleset directory. build.py validates the static provider
definitions, policy targets, duplicate matchers and catch-all placement before
generating the outputs. At runtime, the global script only removes stale
subscription rules that refer to missing dynamic providers/groups and flattens
prepend-rules ahead of the subscription rules. It does not embed domain or IP
data.

DNS is deliberately absent from mac/merge.yaml. Apply config/dns_config.yaml
through Clash Verge Rev's DNS configuration UI.

## iPhone profiles

There are two outputs so you can choose between portability and a smaller
profile:

- `iphone/shadowrocket.conf` is the self-contained offline profile generated
  from `rules/managed.rules`. It does not depend on a third-party rule host.
- `iphone/shadowrocket-ruleset.conf` is the compact profile. It uses
  Shadowrocket `RULE-SET` entries from the native Shadowrocket lists in
  `blackmatrix7/ios_rule_script`, so service-domain maintenance happens
  remotely instead of being embedded in the file.

The compact profile keeps the same policy groups as the offline profile:

- OpenAI and Anthropic → `AI-STABLE` (Singapore)
- Google → `US`
- Instagram, WhatsApp and Telegram → `SG`
- LinkedIn → `SG`
- Facebook, X/Twitter and Microsoft → `US-STABLE`
- Apple, private traffic and China IPs → `DIRECT`
- unmatched traffic → `GLOBAL-AUTO`

Use one parent Rule-Set per service. The upstream project notes that many
parent lists already include their child lists, so importing both can create
duplicates. The compact profile uses the release CDN URLs to reduce surprise
changes; replace `@release` with `@master` only when you explicitly want daily
updates. Rule-Set URLs must be the raw/CDN list URLs, not GitHub HTML pages.

The compact profile depends on network access to the rule host. Keep the
self-contained profile as the fallback for travel, outages, or first-time
diagnosis.

## Build

Run from the repository root:

    python3 build.py

The build validates mac/merge.yaml (providers, policy targets, duplicate
matchers and MATCH placement), validates and de-duplicates rules/managed.rules,
copies the static Mac script template, renders both iPhone profiles, and checks
the compact profile's Rule-Set URLs and policy targets. It also verifies that
config/dns_config.yaml exists. Generated files are replaced atomically so
Clash Verge will not observe a half-written script while the build is running.

Generated outputs:

- mac/auto-proxy-v3.js
- iphone/shadowrocket.conf
- iphone/shadowrocket-ruleset.conf

## Mac setup order

1. Add the SSRDOG or 12VPX subscription to Clash Verge Rev.
2. Apply config/dns_config.yaml in the DNS settings.
3. Apply mac/merge.yaml as the profile Merge overlay.
4. Paste mac/auto-proxy-v3.js into the global script slot.
5. Reactivate the profile and confirm the six groups above are present.
6. Confirm that the final rules include the prepend-rules policy and end with
   MATCH,GLOBAL-AUTO.

If build.py reports a missing/unknown Rule Provider or unknown policy target, fix
mac/merge.yaml and rebuild before copying the generated script. If the active
profile still drops all custom rules, re-apply mac/merge.yaml as the profile
Merge overlay.

## Updating rules

Edit Mac routing policy in mac/merge.yaml. Edit the offline iPhone source list
in rules/managed.rules, or edit the Rule-Set profile template when changing
remote list sources or policy mappings. Then run build.py and review the
generated diff. Do not edit generated files directly.
