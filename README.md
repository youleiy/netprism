# TaurusX-Clash-Pack-v5 — Cross-platform rules

This repository uses a hybrid rule architecture. Precise, user-owned routing
decisions stay in the Mac script; broad, frequently changing domain/IP data
comes from Rule Providers on Mac. iPhone keeps a self-contained Shadowrocket
profile because its rule syntax is different from Mihomo's YAML providers.

The outputs are:

```text
rules/mac-custom.rules ──> build.py ──> mac/auto-proxy-v3.js
mac/merge.yaml          ──> Clash Verge Rev/Mihomo Rule Providers
config/dns_config.yaml  ──> Clash Verge Rev custom DNS configuration

rules/managed.rules     ──> build.py ──> iphone/shadowrocket.conf
```

The explicit regional groups remain available:

- `AI-STABLE`: Singapore-only fallback for ChatGPT, Claude and other AI rules
- `SG`: Singapore URL-test group
- `Tokyo`: Japan/Tokyo URL-test group
- `US`: United States URL-test group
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
- `config/dns_config.yaml` — apply in Clash Verge Rev's custom DNS settings
- `mac/auto-proxy-v3.js` — paste into Clash Verge Rev's global script
- `iphone/shadowrocket.conf` — import into Shadowrocket as a local profile or
  use as the rule/group layer with the SSRDOG node subscription

The Mac build embeds only `rules/mac-custom.rules`, validates that the
providers declared by `mac/merge.yaml` are present, converts Shadowrocket-only
rules out of the Mac output, and rewrites legacy `PROXY` targets to the real
`GLOBAL-AUTO` URL-test group. The iPhone output preserves the full rich list.

## Mac setup order

1. Add the SSRDOG/12VPX profile to Clash Verge Rev.
2. Apply `config/dns_config.yaml` in Clash Verge Rev's custom DNS settings.
   It is the source of DNS/Fake-IP settings; `mac/merge.yaml` intentionally
   does not duplicate a `dns:` block.
3. Apply `mac/merge.yaml` as the profile's Merge overlay. It defines the
   `reject`, `private`, `applications`, `apple`, `icloud`, `direct`, `proxy`,
   `cncidr`, `lancidr`, and `telegramcidr` providers.
4. Paste `mac/auto-proxy-v3.js` into the global script and activate the
   profile.
5. In the final configuration, confirm that `AI-STABLE` points to Singapore,
   `US` is used for `GEOSITE,google`, and the `RULE-SET` entries are loaded.

If the script reports a missing provider, the Merge overlay was not applied
to the active profile. Apply it first, then reactivate the profile.

## Editing rules

For Mac, edit `rules/mac-custom.rules`. Rules are evaluated from top to
bottom. Keep AI, Google, and special-domain overrides above the broad
`RULE-SET,proxy,GLOBAL-AUTO` entry. The final rule is `MATCH,GLOBAL-AUTO`, so
an unmatched domain keeps the project's current global URL-test behavior.

For iPhone, edit `rules/managed.rules`; it remains self-contained and is
rendered into Shadowrocket syntax by `build.py`.

The generated files should not be edited by hand; regenerate them after rule
changes.

The iPhone build removes duplicate matcher keys with the first occurrence
winning and omits the later bundled `# Google` and `# ChatGPT` sections because
their rules are already represented by the curated blocks near the top. Mac
does not embed those broad sections; it delegates broad matching to the
auto-updated providers in `mac/merge.yaml`.
