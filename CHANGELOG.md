# Changelog

## 7.3.0

- Added `iphone/shadowrocket-ruleset.conf`, a compact Shadowrocket profile
  backed by release Rule-Sets from `blackmatrix7/ios_rule_script`.
- Kept `iphone/shadowrocket.conf` as the self-contained offline fallback.
- Preserved the existing policy mapping: AI to Singapore, Google to the US,
  Instagram/WhatsApp/Telegram to Singapore, account traffic to US-STABLE,
  Apple/China/private traffic direct, and unmatched traffic to GLOBAL-AUTO.
- Added `GEOSITE,linkedin,SG` before China fallback providers so LinkedIn is not
  misclassified as direct when a CDN address resolves to a China IP.
- Synchronized both iPhone profiles with explicit LinkedIn domain rules to
  `SG` because Shadowrocket does not support Mihomo `GEOSITE` matching.
- Added build-time validation for remote Rule-Set URLs, policy targets and
  duplicate matchers.

## 7.1.0

- Routed WhatsApp, Instagram and Telegram domains and Telegram IP ranges to
  the Singapore selector for Singapore-based accounts.
- Kept Facebook, X and Microsoft account traffic on US-STABLE.

## 7.2.0

- Moved static Mac Merge validation into build.py: referenced Rule Providers,
  policy targets, duplicate matchers and MATCH placement are checked before
  generation.
- Removed the runtime required-provider loop from the Mac global script.
- Kept only dynamic Rule-SET existence cleanup and prepend-rules flattening at
  runtime, because subscription rules are unavailable during the build.
- Derived allowed dynamic group names from the GROUP definition to avoid
  duplicated policy-name lists.
- Replaced generated outputs atomically so Clash Verge cannot validate a
  temporarily truncated or zero-byte script during a build.

## 7.0.1

- Removed stale subscription rules that reference deleted groups such as
  SSRDoG, preventing profile validation failures after group cleanup.
- Preserved valid Merge rules and normalized the final catch-all to
  MATCH,GLOBAL-AUTO.

## 7.0.0

- Moved all static Mac routing policy into mac/merge.yaml.
- Reduced the Mac global script to dynamic proxy-group creation and Rule
  Provider validation; it no longer embeds managed rules or rewrites rules.
- Added fuzzy, shared node filtering with include-all and exclude-filter.
- Changed SG, Tokyo and US to manual selector groups so regional sessions do
  not change IP unnecessarily.
- Kept AI-STABLE and US-STABLE as fallback groups and GLOBAL-AUTO as the only
  broad URL-test group.
- Added explicit GeoSite policies for OpenAI, Anthropic, Google, Facebook,
  Instagram, X and Microsoft, plus China DIRECT fallbacks and special-domain
  overrides.
- Kept DNS in config/dns_config.yaml and out of the Merge overlay.
- Updated build.py, Mac and iPhone templates, documentation and version to
  7.0.0.

## 6.0.0

- Added the US-STABLE fallback group for authenticated Facebook/Meta, X and
  Microsoft traffic.
- Kept account-related traffic within United States nodes and avoided
  latency-driven switching during active sessions.
- Added matching Mac Mihomo GeoSite rules and iPhone Shadowrocket domain rules.

## 5.0.0

- Renamed the repository package to thunder-clash-pack.
- Added config/dns_config.yaml as the managed Clash Verge Rev DNS/Fake-IP
  configuration source.
- Kept DNS out of mac/merge.yaml because Clash Verge loads it separately.
- Moved stable Mac RULE-SET routing references into mac/merge.yaml.

## 3.1.0

- Split Mac routing into precise rules and auto-updated Rule Providers.
- Added rules/mac-custom.rules for the earlier Mac override workflow.
- Added mac/merge.yaml with Loyalsoldier provider definitions.
- Kept the rich rules/managed.rules source for Shadowrocket output.

## 3.0.0

- Added one shared, domain-rich rule list.
- Added Mac Mihomo and Shadowrocket profile generators.
- Added fuzzy regional groups for Singapore, Tokyo and the United States.
- Set unmatched traffic to GLOBAL-AUTO.
