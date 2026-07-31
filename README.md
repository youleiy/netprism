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
- iPhone rules: rules/managed.rules, rendered to iphone/shadowrocket.conf
- iPhone base profile: src/shadowrocket.template.conf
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
- Facebook, Instagram, X and Microsoft account traffic goes to US-STABLE.
- China GeoSite and China IP traffic go DIRECT.
- Apple, iCloud, private, LAN and application providers keep their dedicated
  actions.
- Unmatched traffic ends at MATCH,GLOBAL-AUTO.

Loyalsoldier Rule Providers are declared in mac/merge.yaml and downloaded by
Mihomo into its local ruleset directory. The global script validates that the
required providers are present, and removes stale subscription rules that
refer to discarded provider groups such as SSRDoG. It does not embed domain or
IP data.

DNS is deliberately absent from mac/merge.yaml. Apply config/dns_config.yaml
through Clash Verge Rev's DNS configuration UI.

## iPhone profile

Shadowrocket cannot consume the Mihomo Rule Provider format directly. The
iPhone profile therefore keeps a generated, self-contained rich rule list.
Its regional groups use manual selectors for SG, Tokyo and US, while
AI-STABLE, US-STABLE and GLOBAL-AUTO retain their stable/fallback behavior.

## Build

Run from the repository root:

    python3 build.py

The build validates and de-duplicates rules/managed.rules, copies the static
Mac script template, and renders the iPhone profile. It also verifies that
config/dns_config.yaml exists.

Generated outputs:

- mac/auto-proxy-v3.js
- iphone/shadowrocket.conf

## Mac setup order

1. Add the SSRDOG or 12VPX subscription to Clash Verge Rev.
2. Apply config/dns_config.yaml in the DNS settings.
3. Apply mac/merge.yaml as the profile Merge overlay.
4. Paste mac/auto-proxy-v3.js into the global script slot.
5. Reactivate the profile and confirm the six groups above are present.
6. Confirm that the final rules include the prepend-rules policy and end with
   MATCH,GLOBAL-AUTO.

If the script reports a missing provider, the Merge overlay is not active on
the selected profile. Apply the Merge overlay before running the script.

## Updating rules

Edit Mac routing policy in mac/merge.yaml. Edit the iPhone source list in
rules/managed.rules. Then run build.py and review the generated diff. Do not
edit generated files directly.
