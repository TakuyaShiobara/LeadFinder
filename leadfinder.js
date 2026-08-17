#!/usr/bin/env node
"use strict";

require("dotenv").config();

const { buildBaseQueries } = require("./src/queries");
const { extractCandidates } = require("./src/extract");
const { dedupeCandidates } = require("./src/dedupe");
const { enrichWithInstagram } = require("./src/instagram");
const { scoreLead } = require("./src/scoring");
const { writeCsv } = require("./src/csv");
const { braveSearch, BraveSearchError } = require("./src/braveSearch");
const { createMockSearch } = require("./src/mockSearch");

function printUsageAndExit() {
  console.error("使い方: node leadfinder.js <エリア> <業種> <取得件数> [--mock]");
  console.error('例:     node leadfinder.js "中野区" "カフェ" 50');
  process.exit(1);
}

function parseArgs(argv) {
  const mock = argv.includes("--mock");
  const positional = argv.filter((a) => !a.startsWith("--"));

  if (positional.length < 3) printUsageAndExit();

  const [area, businessType, countStr] = positional;
  const count = Number.parseInt(countStr, 10);

  if (!area || !businessType || !Number.isInteger(count) || count <= 0) {
    printUsageAndExit();
  }

  return { area, businessType, count, mock };
}

function printError(err) {
  console.error("");
  console.error("✗ エラーが発生しました");
  console.error("--------------------");
  console.error(`内容: ${err.message}`);
  if (err.hint) {
    console.error("");
    console.error(err.hint);
  }
  console.error("");
}

async function main() {
  const { area, businessType, count, mock } = parseArgs(process.argv.slice(2));

  console.log("LeadFinder");
  console.log("====================");
  console.log("");
  console.log(`エリア：${area}`);
  console.log(`業種：${businessType}`);
  console.log(`目標：${count}件`);
  if (mock) console.log("（MOCKモード：APIを呼び出さずサンプルデータで動作します）");
  console.log("");

  const searchFn = mock
    ? createMockSearch(area, businessType, count)
    : (query, opts) => braveSearch(query, { count: Math.min(Math.max(count, 10), 20), ...opts });

  // [1/5] Web検索中
  console.log("[1/5] Web検索中...");
  const baseQueries = buildBaseQueries(area, businessType);
  const allResults = [];
  for (const query of baseQueries) {
    const results = await searchFn(query);
    allResults.push(...results);
  }

  // [2/5] 店舗候補を整理中 (classify + filter out portals-as-noise / job sites / etc.)
  console.log("[2/5] 店舗候補を整理中...");
  const candidates = extractCandidates(allResults, businessType);

  // [3/5] 公式サイトを確認中 (merge multi-mention duplicates; this is where
  // each shop's final "has an official site or not" gets settled)
  console.log("[3/5] 公式サイトを確認中...");
  const { merged, duplicatesRemoved } = dedupeCandidates(candidates);

  // [4/5] Instagramを確認中
  console.log("[4/5] Instagramを確認中...");
  await enrichWithInstagram(merged, searchFn);

  // [5/5] 営業優先度を計算中
  console.log("[5/5] 営業優先度を計算中...");
  const leads = merged
    .map((candidate) => {
      const { score, reason } = scoreLead(candidate);
      return { ...candidate, score, reason };
    })
    .sort((a, b) => b.score - a.score);

  const csvPath = writeCsv(leads, "./output");

  const hpNashiCount = leads.filter((l) => !l.website).length;
  const hpAriCount = leads.length - hpNashiCount;
  const highPriorityCount = leads.filter((l) => l.score >= 80).length;

  console.log("");
  console.log("--------------------");
  console.log("完了");
  console.log("");
  console.log(`検索候補：${candidates.length}件`);
  console.log(`重複削除：${duplicatesRemoved}件`);
  console.log(`営業対象：${leads.length}件`);
  console.log("");
  console.log(`HPなし：${hpNashiCount}件`);
  console.log(`HPあり：${hpAriCount}件`);
  console.log("");
  console.log(`営業優先度80以上：${highPriorityCount}件`);
  console.log("");
  console.log("CSV：");
  console.log(csvPath);
}

main().catch((err) => {
  if (err instanceof BraveSearchError) {
    printError(err);
  } else {
    printError({ message: err.message, hint: "" });
  }
  process.exit(1);
});
