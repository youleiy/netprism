/*
 * thunder-clash-pack - Mac global script.
 * Merge.yaml owns domains and Rule Providers; this script owns dynamic groups
 * and normalizes the final rule order.
 */

function main(config) {
  var GROUP = {
    AI: "AI-STABLE",
    SG: "SG",
    TOKYO: "Tokyo",
    US: "US",
    US_STABLE: "US-STABLE",
    GLOBAL: "GLOBAL-AUTO"
  };
  var TEST_URL = "https://www.gstatic.com/generate_204";
  var FILTER = {
    SG: "(?i)(Singapore|新加坡|狮城|\\bSG\\b|🇸🇬)",
    TOKYO: "(?i)(Tokyo|Japan|日本|东京|東京|\\bJP\\b|🇯🇵)",
    US: "(?i)(United States|USA|美国|San Francisco|旧金山|San Jose|圣何塞|" +
      "Los Angeles|洛杉矶|Seattle|西雅图|New York|纽约|Chicago|芝加哥|" +
      "Dallas|达拉斯|Washington|华盛顿|\\bUS\\b|🇺🇸)"
  };
  var EXCLUDE = "(?i)(下载|链式|中转|备用|流量|剩余|到期|Expire|GB|送中)";

  if (!config || typeof config !== "object") {
    throw new Error("Thunder: invalid configuration object");
  }

  function makeGroup(name, type, filter) {
    var group = {
      name: name,
      type: type,
      "include-all": true,
      "exclude-type": "Direct|Reject|Compatible",
      "exclude-filter": EXCLUDE,
      "empty-fallback": "REJECT"
    };
    if (filter) group.filter = filter;
    if (type === "fallback") {
      group.url = TEST_URL;
      group.interval = 900;
      group.lazy = true;
      group.timeout = 5000;
      group["max-failed-times"] = 3;
    } else if (type === "url-test") {
      group.url = TEST_URL;
      group.interval = 600;
      group.tolerance = 100;
      group.lazy = true;
      group.timeout = 5000;
      group["max-failed-times"] = 2;
    }
    return group;
  }

  config["proxy-groups"] = [
    makeGroup(GROUP.AI, "fallback", FILTER.SG),
    makeGroup(GROUP.SG, "select", FILTER.SG),
    makeGroup(GROUP.TOKYO, "select", FILTER.TOKYO),
    makeGroup(GROUP.US, "select", FILTER.US),
    makeGroup(GROUP.US_STABLE, "fallback", FILTER.US),
    makeGroup(GROUP.GLOBAL, "url-test")
  ];

  var allowed = {
    DIRECT: true,
    REJECT: true,
    "REJECT-DROP": true,
    PASS: true
  };
  for (var groupKey in GROUP) {
    if (Object.prototype.hasOwnProperty.call(GROUP, groupKey)) {
      allowed[GROUP[groupKey]] = true;
    }
  }
  var providers = config["rule-providers"] || {};

  // Merge's prepend-rules is an overlay helper. Mihomo evaluates only rules,
  // so flatten it before filtering. This keeps custom rules ahead of broad
  // providers such as proxy and ChinaMax.
  var prepend = Array.isArray(config["prepend-rules"])
    ? config["prepend-rules"]
    : [];
  var base = Array.isArray(config.rules) ? config.rules : [];
  var source = prepend.concat(base);
  var cleaned = [];
  var seen = {};

  for (var i = 0; i < source.length; i++) {
    if (typeof source[i] !== "string") continue;
    var rule = source[i].trim();
    if (!rule) continue;

    var parts = rule.split(",");
    var kind = String(parts[0]).toUpperCase();
    if (kind === "MATCH" || kind === "FINAL") continue;
    if (parts.length < 3) continue;
    if (kind === "RULE-SET") {
      // Keep a subscription Rule Provider only when both the provider and
      // its target group exist in our normalized configuration. This drops
      // provider rules inherited from an airport profile (for example
      // RULE-SET,Bahamut,🇨🇳 Taiwan) whose original group is not defined here.
      if (!Object.prototype.hasOwnProperty.call(providers, parts[1])) continue;
      if (!allowed[parts[2]]) continue;
    } else if (!allowed[parts[2]]) {
      continue;
    }

    if (!seen[rule]) {
      cleaned.push(rule);
      seen[rule] = true;
    }
  }

  cleaned.push("MATCH," + GROUP.GLOBAL);
  config.rules = cleaned;
  delete config["prepend-rules"];
  return config;
}
