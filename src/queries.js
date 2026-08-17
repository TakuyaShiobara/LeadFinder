"use strict";

/**
 * Builds the fixed set of base search queries used to discover shops.
 * Kept small and fixed (not scaled by requested count) so we never hammer
 * the search API with an unbounded number of requests.
 */
function buildBaseQueries(area, businessType) {
  return [
    `${area} ${businessType}`,
    `${area} ${businessType} Instagram`,
    `${area} ${businessType} 公式サイト`,
    `${area} ${businessType} ホームページ`,
    `${area} ${businessType} 店舗`,
  ];
}

function buildInstagramQuery(shopName) {
  return `${shopName} Instagram`;
}

module.exports = { buildBaseQueries, buildInstagramQuery };
