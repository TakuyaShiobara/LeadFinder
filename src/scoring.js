"use strict";

const { isChainName } = require("./chains");

/**
 * Rule-based 0-100 sales-priority score. No AI/LLM involved.
 *
 * Chains are already filtered out of the candidate list in extract.js, but
 * we re-check here as a defensive floor in case a chain-like name slipped
 * through some other path.
 *
 * This tool never fetches a candidate's own website (per the "no excessive
 * scraping" requirement), so site-quality signals like "HPが古い/簡素" that
 * would require reading the page are not assessable here -- only whether a
 * website/Instagram were found at all. That limitation is documented in
 * the README.
 */
function scoreLead(candidate) {
  if (isChainName(candidate.name)) {
    return { score: 10, reason: "大手チェーンの可能性が高く、営業対象として不適切です" };
  }

  const hasSite = Boolean(candidate.website);
  const hasInstagram = Boolean(candidate.instagram);

  if (!hasSite && hasInstagram) {
    return {
      score: 95,
      reason: "HPなし・Instagram運用あり。個人店の可能性が高く、サイト制作を提案しやすいです",
    };
  }

  if (!hasSite && !hasInstagram) {
    return {
      score: 78,
      reason: "ホームページが見つかりませんでした。SNSの運用状況は確認できていません",
    };
  }

  // hasSite === true from here on
  if (hasInstagram) {
    return {
      score: 45,
      reason: "ホームページは見つかりましたが、内容は未確認です。Instagramも運用しており改善提案の余地があるかもしれません",
    };
  }

  return {
    score: 50,
    reason: "ホームページは見つかりましたが、内容は未確認です。改善提案の余地がある可能性があります",
  };
}

module.exports = { scoreLead };
