# Changelog

## Unreleased

- Route Shadowrocket LAN domains through MetaCubeX `private.list` and check all four previous suffixes weekly.

- Add agent 1.1.0 with manual upgrades, diagnostics, failed commit protection,
  three-way DNS merging, fewer GitHub requests and bounded release/log storage.
- Publish iCloud profiles atomically, reject invalid policy groups and FINAL
  targets, and remove the redundant exact localhost rule.
- Check upstream Shadowrocket lists and domain coverage weekly.

- Route YouTube through PLATFORM on both clients. Add home.arpa and IPv4
  link-local direct rules to Shadowrocket and remove its separate OpenAI list.
- Retire the manually maintained offline profile and legacy PROXY group.
  Use `shadowrocket/shadowrocket-ruleset.conf` for Shadowrocket.

- Add optional CI-gated macOS deployment with Clash verification, versioned
  Shadowrocket iCloud exports, local drift protection and rollback.

- Remove the IM, MEDIA and SOCIAL groups and their dedicated rules. Unmatched
  traffic uses 🛟 FALLBACK with SG as default and GLOBAL-AUTO and US as
  manual alternatives. AI and PLATFORM keep their fixed upstreams.

- Align group order across clients and keep the offline PROXY group on SG
  independently of the default exit. Move client settings into YAML.
- Use IP-CIDR6 for six IPv6 networks in the offline Shadowrocket profile.
- Split client renderers and add schema, provider, rule and DNS checks.
  Validate on Python 3.10, 3.12 and 3.14.

- Generate both clients from shared DNS, proxy groups and routing under
  `src/shared/`. The Clash DNS Override moved from `config/dns_config.yaml`
  to `clash/dns_config.yaml`. Client templates and rules live under `src/`.

- Moved generated profiles from `iphone/` to `shadowrocket/` and from `mac/` to
  `clash/`. Update subscription URLs and local paths. Filenames are unchanged.

- Replaced regional automatic groups with GLOBAL-AUTO for IM, SOCIAL and MEDIA.
  Kept fixed US platform and fixed SG AI/default exits. Removed the redundant
  Mac cleanup script. Mainland video routes directly.
- Removed dedicated HMT entertainment rules, the `HMT-MEDIA` group, and the
  `HMT` region selector on Mac and both Shadowrocket profiles. Mainland video
  rules continue to use `CN-MEDIA`.
- Removed the Shadowrocket source rules the build already skipped or deduplicated.

- Routed overseas non-Google AI through the `AI` business group on Mac and both
  Shadowrocket profiles, with the manual `SG-FIXED` selector as its only
  upstream. Only Mac retains explicit mainland AI routing; Gemini and AI Studio keep their Google routing.

- Mirrored the manual `SG-FIXED` exit for Claude and unmatched traffic in both
  Shadowrocket profiles, preserving other service and China/direct rules.
  Removed legacy GitHub overrides from the rich profile to use default routing.

- Added a manual `SG-FIXED` selector for Mac Claude and unmatched traffic,
  preserving existing known-service and China/direct routing. It selects
  concrete Singapore nodes without automatic failover; no GitHub rule is added.
- Kept Google routing and DNS policy ahead of the broad China category so
  Google-owned `.cn` endpoints use the same United States path as other Google
  services.
- Aligned LinkedIn in the rich Shadowrocket profile with the Singapore-first
  `SOCIAL` policy used by Mac and the compact mobile profile.
- Removed the obsolete, unused Mac custom-rule migration file.
- Added direct-first Mac and Shadowrocket `CN-MEDIA` policies backed by the
  maintained ChinaMedia aggregate, covering mainland Bilibili, Tencent Video,
  iQIYI, Youku, CCTV, Mango TV, Migu Video and other domestic media services.
- Routed Bilibili HMT rules directly to `HMT-MEDIA`, while keeping the
  ChinaMedia aggregate and `CN-MEDIA` policy first for mainland playback.
- Kept the rich Shadowrocket profile offline-capable by embedding the core
  rules for the major mainland video services.
- Mirrored the Mac `HMT` and `HMT-MEDIA` policy into the compact Shadowrocket
  profile with maintained regional entertainment Rule-Sets.
- Routed Gemini and AI Studio through the iPhone `US` group, matching the Mac
  Google/platform policy.
- Restored generation of `iphone/shadowrocket-ruleset.conf` from
  `src/shadowrocket-ruleset.template.conf`.
- Added build-time validation for remote Rule-Set URLs and referenced
  Shadowrocket policy groups.
- Added `config/runtime_config.yaml` for Profile, performance, GeoData,
  Sniffer and TUN settings that were previously absent from the policy-only
  Merge source.
- Added `src/merge-policy.yaml` and updated `build.py` to combine runtime and
  policy sources into the generated `mac/merge.yaml`.
- Added a build-time check that rejects duplicate top-level YAML keys across
  the two Mac Merge source files.
- Simplified `src/merge-policy.yaml` into a policy-only source ordered as proxy
  source note, proxy groups, Rule Providers, and routing rules.
- Replaced most Mac domain lists with maintained `GEOSITE` and `RULE-SET`
  references; retained only three verified explicit exceptions.
- Reduced Mac Rule Providers to `reject`, `applications`, and `direct`.
- Renamed business groups to generic emoji-labelled names: `🤖 AI`,
  `🧩 PLATFORM`, `💬 IM`, `🌐 SOCIAL`, and `🎬 MEDIA`.
- Moved Mac proxy groups and routing rules into `src/merge-policy.yaml`.
- Added regional, instant-messaging, social and media policy groups.
- Routed instant messaging and social services to Singapore-first selectors.
- Routed video/music services to a user-selectable media group with US first.
- Reduced `mac/auto-proxy-v3.js` to subscription-group cleanup only.
- Added a safety check that aborts cleanup when the Merge overlay is missing.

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
