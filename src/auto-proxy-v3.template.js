/*
 * TaurusX-Clash-Pack-v5 - generated Mac script.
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
 *   GLOBAL-AUTO all real nodes URL-test group
 */

function main(config, profileName) {
  var AI_GROUP = "AI-STABLE";
  var SG_GROUP = "SG";
  var TOKYO_GROUP = "Tokyo";
  var US_GROUP = "US";
  var GLOBAL_GROUP = "GLOBAL-AUTO";
  var TEST_URL = "https://www.gstatic.com/generate_204";

  var SG_FILTER = "(?i)(Singapore|新加坡|狮城|\\bSG\\b|🇸🇬)";
  var TOKYO_FILTER = "(?i)(Tokyo|Japan|日本|东京|東京|\\bJP\\b|🇯🇵)";
  var US_FILTER =
    "(?i)(United States|USA|美国|San Francisco|旧金山|San Jose|圣何塞|" +
    "Los Angeles|洛杉矶|Seattle|西雅图|New York|纽约|Chicago|芝加哥|" +
    "Dallas|达拉斯|Washington|华盛顿|\\bUS\\b|🇺🇸)";

  var managedRules = __MANAGED_RULES__;

  if (!config || typeof config !== "object") {
    throw new Error("Thunder: invalid configuration object");
  }

  // Fail early with a useful message when the merge overlay was not applied.
  // The generated rules intentionally reference the providers declared in
  // mac/merge.yaml instead of embedding their thousands of domains here.
  var configuredProviders = config["rule-providers"] || {};
  var requiredProviders = {};
  for (var p = 0; p < managedRules.length; p++) {
    if (typeof managedRules[p] !== "string" ||
        managedRules[p].indexOf("RULE-SET,") !== 0) {
      continue;
    }
    var providerName = managedRules[p].split(",")[1];
    requiredProviders[providerName] = true;
  }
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
  config.rules = managedRules.slice(0);

  // Mihomo uses MATCH as the catch-all rule name. This is also a safety net
  // if a manually edited source list contains FINAL.
  for (var i = 0; i < config.rules.length; i++) {
    if (typeof config.rules[i] === "string" &&
        config.rules[i].indexOf("FINAL,") === 0) {
      config.rules[i] = "MATCH," + config.rules[i].substring(6);
    }
  }

  return config;
}
