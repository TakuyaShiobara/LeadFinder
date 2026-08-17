"use strict";

const { buildBaseQueries } = require("./queries");

// Cycled to generate a mix of cases that exercise the whole pipeline:
// portal-only discovery, official-site detection, Instagram matching,
// chain exclusion, and duplicate merging (both via shared website and
// via shared Instagram URL surfacing from two different queries).
const PATTERN = [
  "no_site_instagram",
  "no_site_no_instagram",
  "has_official_site",
  "has_site_and_instagram",
  "chain",
  "duplicate_instagram",
];

const CHAIN_NAMES_FOR_MOCK = ["スターバックスコーヒー", "ドトールコーヒーショップ"];

function shopName(area, businessType, idx) {
  return `${area}${businessType}${idx + 1}号店`;
}

function buildProfiles(targetCount) {
  const n = Math.max(targetCount, PATTERN.length);
  return Array.from({ length: n }, (_, idx) => ({ idx, type: PATTERN[idx % PATTERN.length] }));
}

/**
 * Returns an async search(query, opts) function with the same shape as
 * serpApiSearch(), backed entirely by deterministic in-memory fake data --
 * no network access at all. Used for `--mock`.
 */
function createMockSearch(area, businessType, targetCount) {
  const [plainQ, igQ, officialQ, homepageQ, shopQ] = buildBaseQueries(area, businessType);
  const profiles = buildProfiles(targetCount);

  const tabelogHit = (p) => ({
    title: `${shopName(area, businessType, p.idx)} (${area}) - 食べログ`,
    url: `https://tabelog.com/mock/${encodeURIComponent(area)}/${1000 + p.idx}/`,
    description: `${area}${p.idx + 1}-${p.idx + 1}-${p.idx + 1} 営業時間 11:00-20:00 ${businessType}`,
  });

  const officialHit = (p) => ({
    title: `${shopName(area, businessType, p.idx)}｜公式サイト`,
    url: `https://www.mock-official-${p.idx + 1}.example.jp/`,
    description: `${shopName(area, businessType, p.idx)}の公式サイトです。`,
  });

  const instagramHit = (p) => ({
    title: `${shopName(area, businessType, p.idx)} (@mock_shop_${p.idx + 1}) • Instagram photos and videos`,
    url: `https://www.instagram.com/mock_shop_${p.idx + 1}/`,
    description: `${shopName(area, businessType, p.idx)}の投稿`,
  });

  const chainHit = (p) => {
    const chainName = CHAIN_NAMES_FOR_MOCK[p.idx % CHAIN_NAMES_FOR_MOCK.length];
    return {
      title: `${chainName}${area}店 - 食べログ`,
      url: `https://tabelog.com/mock-chain/${encodeURIComponent(area)}/${1000 + p.idx}/`,
      description: `${area} ${chainName}`,
    };
  };

  const noiseResults = [
    {
      title: `【急募】${area}${businessType}スタッフ募集`,
      url: "https://townwork.net/job/mock123",
      description: "時給1200円 未経験歓迎",
    },
    { title: `${area} - Wikipedia`, url: "https://ja.wikipedia.org/wiki/mock_area", description: `${area}は日本の地名` },
    {
      title: `${area}の${businessType}10選まとめ`,
      url: "https://example-matome.jp/articles/mock",
      description: "厳選して紹介します",
    },
    {
      title: "格安ホームページ制作会社ならmockエージェンシー",
      url: "https://mock-agency.example.com/",
      description: "ホームページ制作会社としての実績多数",
    },
  ];

  return async function mockSearch(query) {
    if (query === plainQ) {
      const hits = profiles.map((p) => (p.type === "chain" ? chainHit(p) : tabelogHit(p)));
      return [...hits, ...noiseResults];
    }
    if (query === igQ) {
      return profiles
        .filter((p) => p.type === "no_site_instagram" || p.type === "has_site_and_instagram" || p.type === "duplicate_instagram")
        .map(instagramHit);
    }
    if (query === officialQ || query === homepageQ) {
      return profiles.filter((p) => p.type === "has_official_site" || p.type === "has_site_and_instagram").map(officialHit);
    }
    if (query === shopQ) {
      // Same shops resurfacing under a different query -- exercises
      // Instagram-URL-based duplicate merging.
      return profiles.filter((p) => p.type === "duplicate_instagram").map(instagramHit);
    }

    // Anything else is a supplemental "{店舗名} Instagram" lookup.
    const name = query.replace(/\s*Instagram$/, "");
    const matched = profiles.find((p) => p.type === "no_site_no_instagram" && shopName(area, businessType, p.idx) === name);
    if (!matched) return [];
    // "no_site_no_instagram" always lands on an odd idx (PATTERN.length is
    // even and this type sits at offset 1), so alternate on which cycle of
    // the pattern it's in instead -- otherwise every instance would take
    // the same branch and one of the two code paths would never run.
    if (Math.floor(matched.idx / PATTERN.length) % 2 === 0) {
      return [instagramHit(matched)];
    }
    // The other half deliberately return an unrelated account so the
    // name-similarity check rejects it and Instagram stays blank.
    return [
      {
        title: `全然関係ないお店 (@unrelated_${matched.idx}) • Instagram photos and videos`,
        url: `https://www.instagram.com/unrelated_${matched.idx}/`,
        description: "",
      },
    ];
  };
}

module.exports = { createMockSearch };
