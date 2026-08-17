"use strict";

const { buildInstagramQuery } = require("./queries");
const { classifyResult, extractShopName } = require("./classify");
const { normalizeText } = require("./dedupe");

const MAX_LOOKUPS = 40;

function looksLikeSameShop(candidateName, igName) {
  const a = normalizeText(candidateName);
  const b = normalizeText(igName);
  if (!a || !b) return false;
  if (a === b) return true;
  if (a.length >= 3 && b.includes(a)) return true;
  if (b.length >= 3 && a.includes(b)) return true;
  return false;
}

/**
 * For candidates with neither a website nor an Instagram link yet (the
 * highest-value "HPなし" leads, where confirming an active Instagram
 * matters most), runs one supplemental "{店舗名} Instagram" search each,
 * capped at MAX_LOOKUPS to avoid inflating the number of API calls.
 * Only adopts a result that plausibly matches the shop's name; otherwise
 * leaves Instagram blank rather than guessing.
 *
 * @param {Array} candidates
 * @param {(query: string, opts?: object) => Promise<Array>} searchFn
 * @param {(done: number, total: number) => void} [onProgress]
 */
async function enrichWithInstagram(candidates, searchFn, onProgress) {
  const targets = candidates.filter((c) => !c.website && !c.instagram).slice(0, MAX_LOOKUPS);

  for (let i = 0; i < targets.length; i++) {
    const candidate = targets[i];
    try {
      const results = await searchFn(buildInstagramQuery(candidate.name), { count: 5 });
      for (const result of results) {
        const classification = classifyResult(result);
        if (classification.type !== "instagram") continue;
        const igName = extractShopName(result.title, "instagram");
        if (looksLikeSameShop(candidate.name, igName)) {
          candidate.instagram = result.url;
          break;
        }
      }
    } catch {
      // A single failed supplemental lookup shouldn't abort the whole run.
    }
    if (onProgress) onProgress(i + 1, targets.length);
  }

  return candidates;
}

module.exports = { enrichWithInstagram, looksLikeSameShop, MAX_LOOKUPS };
