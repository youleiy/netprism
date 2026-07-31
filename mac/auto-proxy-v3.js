/*
 * thunder-clash-pack - generated Mac global script.
 *
 * Static routing rules are owned by mac/merge.yaml. This script deliberately
 * does not embed domains, IP ranges, or rewrite config.rules. It only removes
 * subscription-provided proxy groups and creates the small set of dynamic
 * groups used by the Merge rules.
 *
 * Groups:
 *   AI-STABLE  Singapore-only fallback for AI services
 *   SG         Singapore manual selection
 *   Tokyo      Japan/Tokyo manual selection
 *   US         United States manual selection
 *   US-STABLE  United States-only fallback for account services
 *   GLOBAL-AUTO all eligible nodes URL-test group
 */

function main(config, profileName) {
  var AI_GROUP = "AI-STABLE";
  var SG_GROUP = "SG";
  var TOKYO_GROUP = "Tokyo";
  var US_GROUP = "US";
  var US_STABLE_GROUP = "US-STABLE";
  var GLOBAL_GROUP = "GLOBAL-AUTO";
  var TEST_URL = "https://www.gstatic.com/generate_204";

  var SG_FILTER = "(?i)(Singapore|新加坡|狮城|\\bSG\\b|🇸🇬)";
  var TOKYO_FILTER = "(?i)(Tokyo|Japan|日本|东京|東京|\\bJP\\b|🇯🇵)";
  var US_FILTER =
    "(?i)(United States|USA|美国|San Francisco|旧金山|San Jose|圣何塞|" +
    "Los Angeles|洛杉矶|Seattle|西雅图|New York|纽约|Chicago|芝加哥|" +
    "Dallas|达拉斯|Washington|华盛顿|\\bUS\\b|🇺🇸)";

  // Exclude subscription metadata and relay/download nodes from every group.
  // Keep this shared so new regional groups cannot accidentally omit it.
  var EXCLUDE_FILTER =
    "(?i)(下载|链式|中转|备用|流量|剩余|到期|Expire|GB|送中)";

  if (!config || typeof config !== "object") {
    throw new Error("Thunder: invalid configuration object");
  }

  // Fail early when the Merge overlay was not applied. Static rules and
  // provider definitions are intentionally kept in mac/merge.yaml.
  var configuredProviders = config["rule-providers"] || {};
  var requiredProviders = {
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

  function dynamicGroup(name, filter, type) {
    var group = {
      name: name,
      type: type,
      "include-all": true,
      filter: filter,
      "exclude-type": "Direct|Reject|Compatible",
      "exclude-filter": EXCLUDE_FILTER,
      "empty-fallback": "REJECT"
    };

    if (type === "fallback") {
      group.url = TEST_URL;
      group.interval = 900;
      group.lazy = true;
      group.timeout = 5000;
      group["max-failed-times"] = 3;
    }

    return group;
  }

  function globalAutoGroup() {
    return {
      name: GLOBAL_GROUP,
      type: "url-test",
      "include-all": true,
      "exclude-type": "Direct|Reject|Compatible",
      "exclude-filter": EXCLUDE_FILTER,
      "empty-fallback": "REJECT",
      url: TEST_URL,
      interval: 600,
      tolerance: 100,
      lazy: true,
      timeout: 5000,
      "max-failed-times": 2
    };
  }

  // Regional groups are manual selectors to avoid unnecessary node churn.
  // AI-STABLE and US-STABLE remain fallbacks for region-sensitive sessions;
  // GLOBAL-AUTO remains the only broad latency-based group.
  config["proxy-groups"] = [
    dynamicGroup(AI_GROUP, SG_FILTER, "fallback"),
    dynamicGroup(SG_GROUP, SG_FILTER, "select"),
    dynamicGroup(TOKYO_GROUP, TOKYO_FILTER, "select"),
    dynamicGroup(US_GROUP, US_FILTER, "select"),
    dynamicGroup(US_STABLE_GROUP, US_FILTER, "fallback"),
    globalAutoGroup()
  ];

  // Rules are deliberately left untouched. Mihomo receives them from the
  // merged mac/merge.yaml, where the routing policy is auditable and editable.
  return config;
}
