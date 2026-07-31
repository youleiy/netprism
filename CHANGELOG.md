# Changelog

## 6.0.0

- Added the `ACCOUNT-US` fallback group for authenticated Facebook/Meta, X and
  Microsoft traffic.
- Kept account-related traffic within United States nodes and avoided
  latency-driven switching during active sessions.
- Added matching Mac Mihomo GeoSite rules and iPhone Shadowrocket domain rules.
- Updated generated group documentation and setup checks.

## Unreleased

- Replaced the Mac OpenAI and Anthropic base-domain lists with the
  `GEOSITE,openai` and `GEOSITE,anthropic` categories.
- Removed Mac companion-domain entries already covered by the OpenAI GeoSite
  category while retaining uncovered authentication, Arkose, and telemetry
  endpoints.

## 5.0.0

- Renamed the repository package to `thunder-clash-pack`.
- Added `config/dns_config.yaml` as the managed Clash Verge Rev DNS/Fake-IP
  configuration source.
- Kept DNS out of `mac/merge.yaml` because Clash Verge loads it separately.
- Preserved the Mac Rule Provider and global-script architecture.
- Moved stable Mac `RULE-SET` routing references into `mac/merge.yaml` under
  `prepend-rules`.
- Updated the global script to preserve compatible Merge rules, remove stale
  references to discarded provider groups, de-duplicate rules, and keep the
  final MATCH rule last.

## 3.1.0

- Split Mac routing into precise rules and auto-updated Rule Providers.
- Added `rules/mac-custom.rules` for AI, Google, and special-domain overrides.
- Added `mac/merge.yaml` with Loyalsoldier provider definitions.
- Mac global script now validates that the Merge providers are loaded before
  applying rules.
- Kept the rich `rules/managed.rules` source for the Shadowrocket output.

## 3.0.0

- Added one shared, domain-rich rule list.
- Added a Mac Mihomo global script generator.
- Added a Shadowrocket profile generator.
- Added fuzzy regional groups for Singapore, Tokyo and the United States.
- Mac now uses `GLOBAL-AUTO` directly; no redundant compatibility group is
  generated.
- iPhone keeps `PROXY = select,GLOBAL-AUTO` for its native rule syntax.
- Set unmatched traffic to `GLOBAL-AUTO`.
- Build output now removes duplicate matcher keys while preserving section
  comments and spacing.
- Build output now skips the redundant bundled `# Google` and `# ChatGPT`
  sections, preventing repeated Google/OpenAI blocks in the iPhone profile too.
