"use strict";

// A small, static list of well-known chains/franchises across common
// business types. Not exhaustive by design -- it exists only to keep
// obvious "not a good sales target" cases out of the candidate list,
// per the "除外: 大手チェーン" requirement.
const CHAIN_KEYWORDS = [
  "スターバックス", "スタバ", "ドトール", "タリーズ", "コメダ珈琲", "コメダ",
  "サンマルクカフェ", "エクセルシオール", "プロント",
  "マクドナルド", "モスバーガー", "ケンタッキー", "バーガーキング",
  "吉野家", "すき家", "松屋", "なか卯",
  "サイゼリヤ", "ガスト", "ジョナサン", "びっくりドンキー", "ジョイフル",
  "セブンイレブン", "セブン-イレブン", "ファミリーマート", "ローソン", "ミニストップ",
  "無印良品", "ユニクロ", "ニトリ", "ダイソー", "セリア",
  "イオン", "西松屋", "QBハウス", "TSUTAYA", "蔦屋書店",
  "銀座カラー", "ホットペッパービューティー",
  "ラウンドワン", "カラオケ館", "ビッグエコー", "コナミスポーツ",
];

function isChainName(name) {
  if (!name) return false;
  return CHAIN_KEYWORDS.some((keyword) => name.includes(keyword));
}

module.exports = { CHAIN_KEYWORDS, isChainName };
