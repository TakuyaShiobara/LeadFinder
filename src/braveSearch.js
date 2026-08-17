"use strict";

const ENDPOINT = "https://api.search.brave.com/res/v1/web/search";

// Brave Search API free/basic plans are limited to roughly 1 request/second.
// We serialize all requests through this module and enforce a minimum gap
// between them so we never hammer the API regardless of how many queries
// the pipeline issues.
const MIN_INTERVAL_MS = 1100;
const MAX_RETRIES = 3;
const RETRY_BACKOFF_MS = [2000, 5000, 10000];

let lastRequestAt = 0;

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

class BraveSearchError extends Error {
  constructor(message, { cause, hint } = {}) {
    super(message);
    this.name = "BraveSearchError";
    this.hint = hint;
    if (cause) this.cause = cause;
  }
}

async function throttle() {
  const wait = MIN_INTERVAL_MS - (Date.now() - lastRequestAt);
  if (wait > 0) await sleep(wait);
  lastRequestAt = Date.now();
}

/**
 * Runs a single Brave Web Search query, retrying on transient errors
 * (rate limiting / 5xx) a bounded number of times.
 *
 * @param {string} query
 * @param {{count?: number}} options
 * @returns {Promise<Array<{title: string, url: string, description: string}>>}
 */
async function braveSearch(query, { count = 20 } = {}) {
  const apiKey = process.env.BRAVE_API_KEY;
  if (!apiKey) {
    throw new BraveSearchError("BRAVE_API_KEY が設定されていません。", {
      hint:
        "原因: .env に BRAVE_API_KEY が無いか、空です。\n" +
        "対処法: .env.example を .env にコピーし、Brave Search API のキーを設定してください。\n" +
        "        （https://api-dashboard.search.brave.com/ で取得できます）\n" +
        "        キーが無くても `--mock` オプションを付ければ動作確認できます。",
    });
  }

  const url = new URL(ENDPOINT);
  url.searchParams.set("q", query);
  url.searchParams.set("count", String(Math.min(count, 20)));

  let lastError;
  for (let attempt = 0; attempt <= MAX_RETRIES; attempt++) {
    await throttle();

    let response;
    try {
      response = await fetch(url, {
        headers: {
          Accept: "application/json",
          "Accept-Encoding": "gzip",
          "X-Subscription-Token": apiKey,
        },
      });
    } catch (err) {
      lastError = new BraveSearchError(`Brave Search APIへの接続に失敗しました: ${err.message}`, {
        cause: err,
        hint:
          "原因: ネットワーク接続の問題、またはBrave Search APIが一時的に利用できない可能性があります。\n" +
          "対処法: インターネット接続を確認し、しばらくしてから再実行してください。",
      });
      if (attempt < MAX_RETRIES) {
        await sleep(RETRY_BACKOFF_MS[attempt]);
        continue;
      }
      throw lastError;
    }

    if (response.status === 401 || response.status === 403) {
      throw new BraveSearchError(`Brave Search APIキーが拒否されました (HTTP ${response.status})`, {
        hint:
          "原因: APIキーが無効、期限切れ、またはプランの権限が不足している可能性があります。\n" +
          "対処法: https://api-dashboard.search.brave.com/ でキーを再確認し、.env の BRAVE_API_KEY を更新してください。",
      });
    }

    if (response.status === 429) {
      const retryAfterHeader = response.headers.get("retry-after");
      const waitMs = retryAfterHeader ? Number(retryAfterHeader) * 1000 : RETRY_BACKOFF_MS[attempt] || 10000;
      if (attempt < MAX_RETRIES) {
        console.log(
          `  ⚠ レート制限に達しました。${Math.round(waitMs / 1000)}秒待機して再試行します… (${attempt + 1}/${MAX_RETRIES})`
        );
        await sleep(waitMs);
        continue;
      }
      throw new BraveSearchError("Brave Search APIのレート制限に達しました (HTTP 429)", {
        hint:
          "原因: 短時間に多くのリクエストを送りすぎています。\n" +
          "対処法: しばらく時間をおいてから再実行するか、Brave Search APIのプランをアップグレードしてください。\n" +
          `        （${MAX_RETRIES}回リトライしましたが解消しませんでした）`,
      });
    }

    if (response.status >= 500) {
      lastError = new BraveSearchError(`Brave Search APIでサーバーエラーが発生しました (HTTP ${response.status})`, {
        hint: "原因: Brave Search API側の一時的な障害の可能性があります。\n対処法: しばらくしてから再実行してください。",
      });
      if (attempt < MAX_RETRIES) {
        await sleep(RETRY_BACKOFF_MS[attempt]);
        continue;
      }
      throw lastError;
    }

    if (!response.ok) {
      const body = await response.text().catch(() => "");
      throw new BraveSearchError(`Brave Search APIがエラーを返しました (HTTP ${response.status})`, {
        hint:
          `原因: リクエスト内容に問題がある可能性があります。詳細: ${body.slice(0, 300)}\n` +
          "対処法: クエリ内容や.envの設定を確認してください。",
      });
    }

    const data = await response.json();
    const results = (data.web && data.web.results) || [];
    return results.map((r) => ({
      title: r.title || "",
      url: r.url || "",
      description: r.description || "",
    }));
  }

  throw lastError || new BraveSearchError("Brave Search APIへのリクエストに失敗しました。");
}

module.exports = { braveSearch, BraveSearchError };
