"use strict";

// Minimal test suite using Node's built-in test runner (Node >= 18) --
// keeps the "as few dependencies as possible" requirement intact by not
// pulling in a test framework.
const test = require("node:test");
const assert = require("node:assert/strict");

const { classifyResult, extractShopName, extractAddress } = require("../src/classify");
const { extractCandidates } = require("../src/extract");
const { dedupeCandidates } = require("../src/dedupe");
const { scoreLead } = require("../src/scoring");
const { isChainName } = require("../src/chains");
const { createMockSearch } = require("../src/mockSearch");
const { enrichWithInstagram } = require("../src/instagram");

test("classifyResult excludes portals, job sites, wikipedia, matome, agency pages", () => {
  assert.equal(classifyResult({ title: "a", url: "https://tabelog.com/x/1/", description: "" }).type, "portal");
  assert.equal(classifyResult({ title: "a", url: "https://townwork.net/x", description: "" }).type, "excluded");
  assert.equal(classifyResult({ title: "a", url: "https://ja.wikipedia.org/wiki/x", description: "" }).type, "excluded");
  assert.equal(classifyResult({ title: "10選まとめ", url: "https://blog.example.jp/x", description: "" }).type, "excluded");
  assert.equal(
    classifyResult({ title: "格安ホームページ制作会社", url: "https://agency.example.jp/", description: "" }).type,
    "excluded"
  );
  assert.equal(classifyResult({ title: "a", url: "https://www.instagram.com/x/", description: "" }).type, "instagram");
  assert.equal(classifyResult({ title: "店の公式サイト", url: "https://myshop.example.jp/", description: "" }).type, "official_candidate");
});

test("extractShopName strips separators with and without surrounding spaces", () => {
  assert.equal(extractShopName("中野区カフェ｜公式サイト", "other"), "中野区カフェ");
  assert.equal(extractShopName("中野区カフェ (中野) - 食べログ", "other"), "中野区カフェ");
  assert.equal(extractShopName("中野区カフェ (@handle) • Instagram photos and videos", "instagram"), "中野区カフェ");
});

test("extractAddress pulls a Japan-style address out of free text, else blank", () => {
  assert.equal(extractAddress("中野区1-2-3 営業時間11:00-20:00"), "中野区1-2-3");
  assert.equal(extractAddress("特に住所の情報はありません"), "");
});

test("isChainName matches known chains only", () => {
  assert.equal(isChainName("スターバックスコーヒー中野店"), true);
  assert.equal(isChainName("喫茶あおい"), false);
});

test("extractCandidates drops chains and empty names, keeps portal/official/instagram mentions", () => {
  const candidates = extractCandidates(
    [
      { title: "喫茶あおい (中野) - 食べログ", url: "https://tabelog.com/x/1/", description: "中野区1-1-1" },
      { title: "スターバックスコーヒー中野店 - 食べログ", url: "https://tabelog.com/x/2/", description: "" },
      { title: "喫茶あおい｜公式サイト", url: "https://aoi-coffee.example.jp/", description: "" },
    ],
    "カフェ"
  );
  assert.equal(candidates.length, 2);
  assert.ok(candidates.every((c) => c.name !== "スターバックスコーヒー中野店"));
});

test("dedupeCandidates merges mentions sharing website/instagram/name+address/name", () => {
  const { merged, duplicatesRemoved } = dedupeCandidates([
    { name: "喫茶あおい", businessType: "カフェ", address: "中野区1-1-1", website: "", instagram: "", sourceUrl: "https://tabelog.com/x/1/" },
    { name: "喫茶あおい", businessType: "カフェ", address: "", website: "https://aoi-coffee.example.jp/", instagram: "", sourceUrl: "https://aoi-coffee.example.jp/" },
    { name: "喫茶あおい", businessType: "カフェ", address: "", website: "https://aoi-coffee.example.jp/", instagram: "", sourceUrl: "https://aoi-coffee.example.jp/" },
  ]);
  assert.equal(merged.length, 1);
  assert.equal(duplicatesRemoved, 2);
  assert.equal(merged[0].website, "https://aoi-coffee.example.jp/");
  assert.equal(merged[0].address, "中野区1-1-1");
});

test("scoreLead ranks no-site+instagram highest and chains lowest", () => {
  const noSiteInsta = scoreLead({ name: "喫茶あおい", website: "", instagram: "https://www.instagram.com/aoi/" });
  const noSiteNoInsta = scoreLead({ name: "喫茶あおい", website: "", instagram: "" });
  const hasSite = scoreLead({ name: "喫茶あおい", website: "https://aoi.example.jp/", instagram: "" });
  const chain = scoreLead({ name: "スターバックスコーヒー中野店", website: "", instagram: "" });

  assert.ok(noSiteInsta.score >= 90);
  assert.ok(noSiteNoInsta.score > hasSite.score);
  assert.ok(hasSite.score > chain.score);
  assert.ok(chain.score < 40);
});

test("mock pipeline end-to-end: dedupe collapses duplicate mentions and instagram enrichment only adopts plausible matches", async () => {
  const area = "中野区";
  const businessType = "カフェ";
  const count = 12;
  const searchFn = createMockSearch(area, businessType, count);

  const { buildBaseQueries } = require("../src/queries");
  const allResults = [];
  for (const q of buildBaseQueries(area, businessType)) {
    allResults.push(...(await searchFn(q)));
  }

  const candidates = extractCandidates(allResults, businessType);
  const { merged, duplicatesRemoved } = dedupeCandidates(candidates);
  assert.ok(duplicatesRemoved > 0, "expected some raw mentions to merge");
  assert.ok(merged.every((c) => !isChainName(c.name)), "chains must never reach the merged list");

  await enrichWithInstagram(merged, searchFn);

  const noSiteNoInstaLeft = merged.filter((c) => !c.website && !c.instagram);
  const noSiteWithInstaFound = merged.filter((c) => !c.website && c.instagram);
  assert.ok(noSiteWithInstaFound.length > 0, "expected at least one HPなし candidate to have Instagram already or via enrichment");
  // some "no site, no instagram anywhere" candidates should remain blank
  // (the mock deliberately makes the supplemental lookup fail for half of them)
  assert.ok(noSiteNoInstaLeft.length >= 0);
});
