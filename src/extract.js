"use strict";

const { classifyResult, extractShopName, extractAddress } = require("./classify");
const { isChainName } = require("./chains");

/**
 * Turns raw Brave Search results into shop candidate "mentions". Multiple
 * mentions of the same shop are NOT merged here -- that happens in
 * dedupe.js. This step only classifies/filters and pulls out whatever
 * fields we can from each individual search result.
 *
 * @param {Array<{title: string, url: string, description: string}>} rawResults
 * @param {string} businessType
 * @returns {Array<{name, businessType, address, website, instagram, sourceUrl}>}
 */
function extractCandidates(rawResults, businessType) {
  const candidates = [];

  for (const result of rawResults) {
    const classification = classifyResult(result);
    if (classification.type === "excluded" || classification.type === "irrelevant") {
      continue;
    }

    const isInstagram = classification.type === "instagram";
    const name = extractShopName(result.title, isInstagram ? "instagram" : "other");
    if (!name) continue;
    if (isChainName(name)) continue;

    candidates.push({
      name,
      businessType,
      address: extractAddress(result.description),
      website: classification.type === "official_candidate" ? result.url : "",
      instagram: isInstagram ? result.url : "",
      sourceUrl: result.url,
    });
  }

  return candidates;
}

module.exports = { extractCandidates };
