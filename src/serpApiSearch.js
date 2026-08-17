"use strict";

const ENDPOINT = "https://serpapi.com/search.json";

// SerpApi plans generally allow a higher throughput than Brave's free
// tier, but we still pace requests and cap retries so we never hammer the
// API regardless of how many queries the pipeline issues.
const MIN_INTERVAL_MS = 600;
const MAX_RETRIES = 3;
const RETRY_BACKOFF_MS = [2000, 5000, 10000];

let lastRequestAt = 0;

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

class SerpApiError extends Error {
  constructor(message, { cause, hint } = {}) {
    super(message);
    this.name = "SerpApiError";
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
 * Runs a single Google web search via SerpApi, retrying on transient
 * errors (rate limiting / 5xx) a bounded number of times.
 *
 * @param {string} query
 * @param {{count?: number}} options
 * @returns {Promise<Array<{title: string, url: string, description: string}>>}
 */
async function serpApiSearch(query, { count = 20 } = {}) {
  const apiKey = process.env.SERPAPI_API_KEY;
  if (!apiKey) {
    throw new SerpApiError("SERPAPI_API_KEY が設定されていません。", {
      hint:
        "原因: .env に SERPAPI_API_KEY が無いか、空です。\n" +
        "対処法: .env.example を .env にコピーし、SerpApi のAPIキーを設定してください。\n" +
        "        （https://serpapi.com/manage-api-key で取得できます）\n" +
        "        キーが無くても `--mock` オプションを付ければ動作確認できます。",
    });
  }

  const url = new URL(ENDPOINT);
  url.searchParams.set("engine", "google");
  url.searchParams.set("q", query);
  url.searchParams.set("num", String(Math.min(count, 20)));
  url.searchParams.set("hl", "ja");
  url.searchParams.set("gl", "jp");
  url.searchParams.set("google_domain", "google.co.jp");
  url.searchParams.set("api_key", apiKey);

  let lastError;
  for (let attempt = 0; attempt <= MAX_RETRIES; attempt++) {
    await throttle();

    let response;
    try {
      response = await fetch(url);
    } catch (err) {
      lastError = new SerpApiError(`SerpApiへの接続に失敗しました: ${err.message}`, {
        cause: err,
        hint:
          "原因: ネットワーク接続の問題、またはSerpApiが一時的に利用できない可能性があります。\n" +
          "対処法: インターネット接続を確認し、しばらくしてから再実行してください。",
      });
      if (attempt < MAX_RETRIES) {
        await sleep(RETRY_BACKOFF_MS[attempt]);
        continue;
      }
      throw lastError;
    }

    if (response.status === 401 || response.status === 403) {
      const body = await response.json().catch(() => ({}));
      throw new SerpApiError(`SerpApiキーが拒否されました (HTTP ${response.status})`, {
        hint:
          `原因: APIキーが無効、または無料枠の検索回数を使い切っている可能性があります。${
            body.error ? `\n        SerpApiからのメッセージ: ${body.error}` : ""
          }\n` +
          "対処法: https://serpapi.com/manage-api-key でキーと残り検索回数を確認し、.env の SERPAPI_API_KEY を更新してください。",
      });
    }

    if (response.status === 429) {
      const waitMs = RETRY_BACKOFF_MS[attempt] || 10000;
      if (attempt < MAX_RETRIES) {
        console.log(
          `  ⚠ レート制限に達しました。${Math.round(waitMs / 1000)}秒待機して再試行します… (${attempt + 1}/${MAX_RETRIES})`
        );
        await sleep(waitMs);
        continue;
      }
      throw new SerpApiError("SerpApiのレート制限に達しました (HTTP 429)", {
        hint:
          "原因: 短時間に多くのリクエストを送りすぎています。\n" +
          "対処法: しばらく時間をおいてから再実行するか、SerpApiのプランをアップグレードしてください。\n" +
          `        （${MAX_RETRIES}回リトライしましたが解消しませんでした）`,
      });
    }

    if (response.status >= 500) {
      lastError = new SerpApiError(`SerpApiでサーバーエラーが発生しました (HTTP ${response.status})`, {
        hint: "原因: SerpApi側の一時的な障害の可能性があります。\n対処法: しばらくしてから再実行してください。",
      });
      if (attempt < MAX_RETRIES) {
        await sleep(RETRY_BACKOFF_MS[attempt]);
        continue;
      }
      throw lastError;
    }

    if (!response.ok) {
      const body = await response.text().catch(() => "");
      throw new SerpApiError(`SerpApiがエラーを返しました (HTTP ${response.status})`, {
        hint:
          `原因: リクエスト内容に問題がある可能性があります。詳細: ${body.slice(0, 300)}\n` +
          "対処法: クエリ内容や.envの設定を確認してください。",
      });
    }

    const data = await response.json();
    if (data.error) {
      throw new SerpApiError(`SerpApiがエラーを返しました: ${data.error}`, {
        hint: "対処法: https://serpapi.com/manage-api-key でアカウント状況（残り検索回数など）を確認してください。",
      });
    }

    const results = data.organic_results || [];
    return results.map((r) => ({
      title: r.title || "",
      url: r.link || "",
      description: r.snippet || "",
    }));
  }

  throw lastError || new SerpApiError("SerpApiへのリクエストに失敗しました。");
}

module.exports = { serpApiSearch, SerpApiError };
