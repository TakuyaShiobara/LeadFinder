"use strict";

// Domains that are review/reservation portals -- useful for *discovering*
// that a shop exists, but must never be treated as the shop's own website.
const PORTAL_DOMAINS = [
  "tabelog.com",
  "hotpepper.jp",
  "beauty.hotpepper.jp",
  "retty.me",
  "yelp.co.jp",
  "yelp.com",
  "google.com",
  "goo.gl",
  "maps.app.goo.gl",
  "gnavi.co.jp",
  "favy.jp",
  "epark.jp",
  "ozmall.co.jp",
  "ekiten.jp",
  "rakuten.co.jp",
  "ikyu.com",
  "jalan.net",
];

// Domains that must be excluded entirely -- not even usable as a
// discovery source for a shop candidate.
const JOB_SITE_DOMAINS = [
  "indeed.com",
  "townwork.net",
  "baitoru.com",
  "mynavi.jp",
  "rikunabi.com",
  "inshokuten.com",
  "en-japan.com",
  "doda.jp",
  "type.jp",
  "wantedly.com",
];

const WIKI_DOMAINS = ["wikipedia.org"];

const SNS_OTHER_DOMAINS = ["facebook.com", "twitter.com", "x.com", "tiktok.com", "line.me", "youtube.com"];

// Fairly specific phrases so we don't false-positive on a shop page that
// merely mentions the word "ホームページ" in passing.
const AGENCY_KEYWORDS = [
  "ホームページ制作会社",
  "ホームページ制作費",
  "web制作会社",
  "サイト制作会社",
  "制作実績",
  "ランディングページ制作",
  "lp制作",
  "ホームページ作成サービス",
];

const MATOME_TITLE_RE = /\d+選|まとめ|ランキング|特集|ベスト\d+/;
const MATOME_URL_RE = /matome|ranking/i;

const ADDRESS_RE =
  /(?:[^\s、。,]{2,6}(?:都|道|府|県))?[^\s、。,]{1,10}(?:市|区|町|村)[^\s、。,]{0,15}\d{1,4}[-−ー－丁目]{1,3}\d{0,4}(?:[-−ー－]\d{1,4})?/;

function hostnameOf(url) {
  try {
    return new URL(url).hostname.replace(/^www\./, "").toLowerCase();
  } catch {
    return null;
  }
}

function isAgencyPage(title, description) {
  const text = `${title} ${description}`.toLowerCase();
  return AGENCY_KEYWORDS.some((kw) => text.includes(kw.toLowerCase()));
}

function isMatomePage(title, url) {
  return MATOME_TITLE_RE.test(title || "") || MATOME_URL_RE.test(url || "");
}

/**
 * Classifies a single Brave Search result.
 * @returns {{type: string, hostname?: string, reason?: string}}
 */
function classifyResult(result) {
  const { title = "", url = "", description = "" } = result;
  const hostname = hostnameOf(url);
  if (!hostname) return { type: "irrelevant", reason: "URLを解釈できません" };

  if (JOB_SITE_DOMAINS.some((d) => hostname.includes(d))) {
    return { type: "excluded", reason: "求人サイト" };
  }
  if (WIKI_DOMAINS.some((d) => hostname.includes(d))) {
    return { type: "excluded", reason: "Wikipedia" };
  }
  if (isMatomePage(title, url)) {
    return { type: "excluded", reason: "まとめ・ランキングサイト" };
  }
  if (isAgencyPage(title, description)) {
    return { type: "excluded", reason: "ホームページ制作会社" };
  }
  if (hostname.includes("instagram.com")) {
    return { type: "instagram", hostname };
  }
  if (SNS_OTHER_DOMAINS.some((d) => hostname.includes(d))) {
    return { type: "excluded", reason: "対象外SNS" };
  }
  if (PORTAL_DOMAINS.some((d) => hostname.includes(d))) {
    return { type: "portal", hostname };
  }
  return { type: "official_candidate", hostname };
}

function extractShopName(title, type) {
  let name = title || "";

  if (type === "instagram") {
    const atIdx = name.indexOf(" (@");
    if (atIdx !== -1) {
      name = name.slice(0, atIdx);
    } else {
      name = name.split("•")[0];
    }
  } else {
    // "｜" and "::" are almost always used as page-title separators even
    // without surrounding spaces (e.g. "店名｜公式サイト"); other
    // separators like "-" require surrounding spaces so we don't split a
    // shop name that legitimately contains a hyphen.
    const parts = name.split(/\s[-–—|:]{1,2}\s|\s::\s|::|｜/);
    name = parts[0];
  }

  // strip a trailing parenthetical (station/area hint) like "店名（〇〇駅）"
  name = name.replace(/[(（][^()（）]{0,20}[)）]\s*$/, "");
  return name.trim();
}

function extractAddress(text) {
  if (!text) return "";
  const m = text.match(ADDRESS_RE);
  return m ? m[0] : "";
}

function extractInstagramHandle(url) {
  try {
    const path = new URL(url).pathname.replace(/^\/+|\/+$/g, "");
    return path.split("/")[0] || "";
  } catch {
    return "";
  }
}

module.exports = {
  classifyResult,
  extractShopName,
  extractAddress,
  extractInstagramHandle,
  hostnameOf,
};
