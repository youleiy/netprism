/*
 * thunder-clash-pack - generated Mac script.
 *
 * Do not edit mac/auto-proxy-v3.js directly. Edit rules/mac-custom.rules and
 * run build.py. Broad domain/IP lists are loaded from mac/merge.yaml through
 * Rule Providers. The script deliberately removes provider-created groups
 * and recreates only the stable groups below, while keeping all nodes.
 *
 * Groups:
 *   AI-STABLE  Singapore-only fallback for ChatGPT/Claude and other AI rules
 *   SG         Singapore URL-test group
 *   Tokyo      Japan/Tokyo URL-test group
 *   US         United States URL-test group
 *   ACCOUNT-US United States-only fallback for account-related services
 *   GLOBAL-AUTO all real nodes URL-test group
 *
 * Stable RULE-SET references are supplied by mac/merge.yaml. This script
 * keeps the precise user-owned rules first, preserves compatible rules that
 * already came from the Merge overlay, and places MATCH last.
 */

function main(config, profileName) {
  var AI_GROUP = "AI-STABLE";
  var SG_GROUP = "SG";
  var TOKYO_GROUP = "Tokyo";
  var US_GROUP = "US";
  var ACCOUNT_GROUP = "ACCOUNT-US";
  var GLOBAL_GROUP = "GLOBAL-AUTO";
  var TEST_URL = "https://www.gstatic.com/generate_204";

  var SG_FILTER = "(?i)(Singapore|新加坡|狮城|\\bSG\\b|🇸🇬)";
  var TOKYO_FILTER = "(?i)(Tokyo|Japan|日本|东京|東京|\\bJP\\b|🇯🇵)";
  var US_FILTER =
    "(?i)(United States|USA|美国|San Francisco|旧金山|San Jose|圣何塞|" +
    "Los Angeles|洛杉矶|Seattle|西雅图|New York|纽约|Chicago|芝加哥|" +
    "Dallas|达拉斯|Washington|华盛顿|\\bUS\\b|🇺🇸)";

  var managedRules = [
  // Thunder Mac-only overrides.
  // Keep precise, user-owned routing decisions here. Broad domain lists are
  // supplied by mac/merge.yaml through Loyalsoldier Rule Providers.

  // ============================================================
  // AI services: Singapore-only fallback
  // OpenAI and Anthropic are maintained by the current MetaCubeX GeoSite data.
  // Keeping these as categories gives broader coverage than a short hand list.
  // ============================================================
  "GEOSITE,openai,AI-STABLE",
  "GEOSITE,anthropic,AI-STABLE",
  "DOMAIN-SUFFIX,gemini.google.com,AI-STABLE",
  "DOMAIN-SUFFIX,aistudio.google.com,AI-STABLE",
  "DOMAIN-SUFFIX,ai.google.dev,AI-STABLE",
  "DOMAIN-SUFFIX,generativeai.google,AI-STABLE",
  "DOMAIN-SUFFIX,notebooklm.google.com,AI-STABLE",
  "DOMAIN-SUFFIX,perplexity.ai,AI-STABLE",
  "DOMAIN-SUFFIX,openrouter.ai,AI-STABLE",
  "DOMAIN-SUFFIX,x.ai,AI-STABLE",
  "DOMAIN-SUFFIX,grok.com,AI-STABLE",
  "DOMAIN-SUFFIX,mistral.ai,AI-STABLE",
  "DOMAIN-SUFFIX,cohere.com,AI-STABLE",
  "DOMAIN-SUFFIX,poe.com,AI-STABLE",
  "DOMAIN-SUFFIX,character.ai,AI-STABLE",

  // ChatGPT/OpenAI companion endpoints.
  "DOMAIN,api.statsig.com,AI-STABLE",
  "DOMAIN,openai-api.arkoselabs.com,AI-STABLE",
  "DOMAIN,static.cloudflareinsights.com,AI-STABLE",
  "DOMAIN-KEYWORD,openaicom-api,AI-STABLE",
  "DOMAIN-SUFFIX,algolia.net,AI-STABLE",
  "DOMAIN-SUFFIX,auth0.com,AI-STABLE",
  "DOMAIN-SUFFIX,cdn.cloudflare.net,AI-STABLE",
  "DOMAIN-SUFFIX,challenges.cloudflare.com,AI-STABLE",
  "DOMAIN-SUFFIX,client-api.arkoselabs.com,AI-STABLE",
  "DOMAIN-SUFFIX,events.statsigapi.net,AI-STABLE",
  "DOMAIN-SUFFIX,featuregates.org,AI-STABLE",
  "DOMAIN-SUFFIX,identrust.com,AI-STABLE",
  "DOMAIN-SUFFIX,intercom.io,AI-STABLE",
  "DOMAIN-SUFFIX,intercomcdn.com,AI-STABLE",
  "DOMAIN-SUFFIX,launchdarkly.com,AI-STABLE",
  "DOMAIN-SUFFIX,segment.io,AI-STABLE",
  "DOMAIN-SUFFIX,sentry.io,AI-STABLE",
  "DOMAIN-SUFFIX,stripe.com,AI-STABLE",
  "IP-CIDR,24.199.123.28/32,AI-STABLE,no-resolve",
  "IP-CIDR,45.76.214.191/32,AI-STABLE,no-resolve",
  "IP-CIDR,64.23.132.171/32,AI-STABLE,no-resolve",
  "IP-CIDR,143.198.200.27/32,AI-STABLE,no-resolve",
  "IP-CIDR,159.89.204.203/32,AI-STABLE,no-resolve",

  // ============================================================
  // Google: explicit US policy
  // GEOSITE is intentionally handled before the broad proxy provider.
  // ============================================================
  "GEOSITE,google,US",

  // ============================================================
  // Local/special overrides
  // ============================================================
  "DOMAIN-SUFFIX,infinitynewtab.com,DIRECT",
  "DOMAIN-SUFFIX,zhizhenzhihe.com,DIRECT",
  "DOMAIN-SUFFIX,america.api.translate.zvo.cn,GLOBAL-AUTO",

  // Apple Intelligence relay and Copilot need an overseas route.
  "DOMAIN-SUFFIX,apple-relay.akamaized.net,GLOBAL-AUTO",
  "DOMAIN-SUFFIX,apple-relay.apple.com,GLOBAL-AUTO",
  "DOMAIN-SUFFIX,apple-relay.cloudflare.com,GLOBAL-AUTO",
  "DOMAIN-SUFFIX,apple-relay.fastly-edge.com,GLOBAL-AUTO",
  "DOMAIN-SUFFIX,apple-relay.mask.apple-dns.net,GLOBAL-AUTO",
  "DOMAIN,copilot.microsoft.com,GLOBAL-AUTO",
  "DOMAIN,copilot.bing.com,GLOBAL-AUTO",

  // ============================================================
  // Account-related services: stable United States fallback
  // Keep Facebook/Meta, X and Microsoft account traffic in one region.
  // This is a fallback group, not a latency-based URL-test group, to reduce
  // unnecessary public-IP changes during an authenticated session.
  // ============================================================
  "GEOSITE,facebook,ACCOUNT-US",
  "GEOSITE,instagram,ACCOUNT-US",
  "GEOSITE,x,ACCOUNT-US",
  "GEOSITE,microsoft,ACCOUNT-US",
  "DOMAIN-SUFFIX,meta.com,ACCOUNT-US",
  "DOMAIN-SUFFIX,twitter.com,ACCOUNT-US",
  "DOMAIN-SUFFIX,twimg.com,ACCOUNT-US",

  // Provider definitions and their stable RULE-SET routing are maintained in
  // mac/merge.yaml. Keeping them in the Merge overlay avoids embedding these
  // references in the generated global script.

  // Mainland China IP fallback. Explicit AI/Google/overseas overrides above
  // take precedence before this geographic fallback is evaluated.
  "GEOIP,CN,DIRECT,no-resolve",

  // Preserve the current project behavior for unmatched traffic.
  "MATCH,GLOBAL-AUTO"
];

  if (!config || typeof config !== "object") {
    throw new Error("Thunder: invalid configuration object");
  }

  // Fail early with a useful message when the merge overlay was not applied.
  // The generated rules intentionally reference providers declared in
  // mac/merge.yaml instead of embedding their thousands of domains here.
  var configuredProviders = config["rule-providers"] || {};
  var requiredProviders = {
    // These providers are intentionally defined and referenced by
    // mac/merge.yaml, rather than embedded in the generated script.
    applications: true,
    private: true,
    reject: true,
    apple: true,
    icloud: true,
    direct: true,
    telegramcidr: true,
    proxy: true,
    cncidr: true,
    lancidr: true
  };
  for (var providerName in requiredProviders) {
    if (!Object.prototype.hasOwnProperty.call(configuredProviders, providerName)) {
      throw new Error(
        "Thunder: missing Rule Provider '" + providerName +
        "'. Apply mac/merge.yaml before running the global script."
      );
    }
  }

  function regionalGroup(name, filter, groupType) {
    return {
      name: name,
      type: groupType,
      "include-all": true,
      filter: filter,
      "exclude-type": "Direct|Reject|Compatible",
      "empty-fallback": "REJECT",
      url: TEST_URL,
      interval: 600,
      tolerance: 100,
      lazy: true,
      timeout: 5000,
      "max-failed-times": groupType === "fallback" ? 3 : 2
    };
  }

  var groups = [];
  groups.push(regionalGroup(AI_GROUP, SG_FILTER, "fallback"));
  groups.push(regionalGroup(SG_GROUP, SG_FILTER, "url-test"));
  groups.push(regionalGroup(TOKYO_GROUP, TOKYO_FILTER, "url-test"));
  groups.push(regionalGroup(US_GROUP, US_FILTER, "url-test"));
  groups.push({
    name: ACCOUNT_GROUP,
    type: "fallback",
    "include-all": true,
    filter: US_FILTER,
    "exclude-type": "Direct|Reject|Compatible",
    "exclude-filter": "(?i)(下载|链式|中转|送中|备用|流量|剩余|到期|Expire|GB)",
    "empty-fallback": "REJECT",
    url: TEST_URL,
    interval: 900,
    lazy: true,
    timeout: 5000,
    "max-failed-times": 3
  });
  groups.push({
    name: GLOBAL_GROUP,
    type: "url-test",
    "include-all": true,
    "exclude-type": "Direct|Reject|Compatible",
    "empty-fallback": "REJECT",
    url: TEST_URL,
    interval: 600,
    tolerance: 100,
    lazy: true,
    timeout: 5000,
    "max-failed-times": 2
  });

  config["proxy-groups"] = groups;

  // Merge overlays can provide stable RULE-SET entries through
  // `prepend-rules`. Keep those entries instead of replacing the complete
  // rule list. The subscription may also contain provider-created rules that
  // point to groups this script removes, so only preserve rules whose target
  // is a built-in action or one of our generated groups.
  var allowedTargets = {
    "DIRECT": true,
    "REJECT": true,
    "REJECT-DROP": true,
    "AI-STABLE": true,
    "SG": true,
    "Tokyo": true,
    "US": true,
    "ACCOUNT-US": true,
    "GLOBAL-AUTO": true
  };

  function normalizeRule(rule) {
    if (typeof rule !== "string") {
      return null;
    }
    var normalized = rule.trim();
    if (!normalized) {
      return null;
    }
    if (normalized.indexOf("FINAL,") === 0) {
      normalized = "MATCH," + normalized.substring(6);
    }
    return normalized;
  }

  function isCatchAll(rule) {
    return rule.indexOf("MATCH,") === 0 || rule.indexOf("FINAL,") === 0;
  }

  function hasAllowedTarget(rule) {
    var parts = rule.split(",");
    if (parts.length < 3) {
      return false;
    }
    return Object.prototype.hasOwnProperty.call(allowedTargets, parts[2]);
  }

  var combinedRules = [];
  var seenRules = {};

  function addRule(rule, preserveExisting) {
    var normalized = normalizeRule(rule);
    if (!normalized || isCatchAll(normalized)) {
      return;
    }
    if (preserveExisting && !hasAllowedTarget(normalized)) {
      return;
    }
    if (seenRules[normalized]) {
      return;
    }
    seenRules[normalized] = true;
    combinedRules.push(normalized);
  }

  // Precise Thunder rules always win over broad provider rules.
  for (var i = 0; i < managedRules.length; i++) {
    addRule(managedRules[i], false);
  }

  // Preserve `prepend-rules` from the merged profile, plus compatible rules
  // from the subscription. Invalid references to removed provider groups
  // such as PROXY or SSRDOG are intentionally discarded.
  var existingRules = Array.isArray(config.rules) ? config.rules : [];
  for (var j = 0; j < existingRules.length; j++) {
    addRule(existingRules[j], true);
  }

  // Mihomo uses MATCH as the catch-all rule name. Keep it last so that the
  // rules preserved from merge.yaml remain reachable.
  combinedRules.push("MATCH," + GLOBAL_GROUP);
  config.rules = combinedRules;

  return config;
}
