/*
 * Thunder Clash Pack - generated Mac cleanup script.
 *
 * Proxy groups and routing rules are owned by mac/merge.yaml. This global
 * script only removes groups created by a subscription. It keeps the groups
 * declared by Merge structurally, so group names do not need to be duplicated
 * in JavaScript and new region/business groups can be added in YAML alone.
 */

function main(config) {
  if (!config || typeof config !== "object") {
    throw new Error("Thunder: invalid configuration object");
  }

  var groups = Array.isArray(config["proxy-groups"])
    ? config["proxy-groups"]
    : [];
  var keep = {};
  var managedRootCount = 0;

  // Region groups in merge.yaml use include-all. They are the roots of the
  // user-owned group graph; business groups reference these roots by proxy
  // name. Subscription groups normally contain only concrete node names.
  for (var i = 0; i < groups.length; i++) {
    var group = groups[i];
    if (group && group.name && group["include-all"] === true) {
      keep[group.name] = true;
      managedRootCount += 1;
    }
  }

  if (managedRootCount === 0) {
    throw new Error(
      "Thunder: merge.yaml proxy-groups were not applied; " +
      "cleanup was aborted"
    );
  }

  // Keep every user-owned selector/fallback that references a kept region or
  // another already-kept group. Repeat for nested business groups.
  var changed = true;
  while (changed) {
    changed = false;
    for (var j = 0; j < groups.length; j++) {
      var candidate = groups[j];
      if (!candidate || !candidate.name || keep[candidate.name]) {
        continue;
      }
      var proxies = Array.isArray(candidate.proxies) ? candidate.proxies : [];
      for (var k = 0; k < proxies.length; k++) {
        if (keep[proxies[k]]) {
          keep[candidate.name] = true;
          changed = true;
          break;
        }
      }
    }
  }

  var cleaned = [];
  for (var n = 0; n < groups.length; n++) {
    var current = groups[n];
    if (current && current.name && keep[current.name]) {
      cleaned.push(current);
    }
  }

  config["proxy-groups"] = cleaned;
  return config;
}
