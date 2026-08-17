"use strict";

const fs = require("fs");
const path = require("path");

const HEADERS = [
  "店舗名",
  "業種",
  "住所",
  "Webサイト",
  "Instagram",
  "HP有無",
  "営業優先度",
  "営業理由",
  "情報元URL",
  "調査日時",
];

function pad(n) {
  return String(n).padStart(2, "0");
}

function formatFileStamp(date) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}_${pad(date.getHours())}-${pad(
    date.getMinutes()
  )}`;
}

function formatDisplayTimestamp(date) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(
    date.getMinutes()
  )}:${pad(date.getSeconds())}`;
}

function escapeCsvField(value) {
  const str = String(value ?? "");
  if (/[",\n\r]/.test(str)) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

/**
 * @param {Array<{name, businessType, address, website, instagram, score, reason, sourceUrl}>} leads
 * @param {string} outputDir
 * @returns {string} the path of the written CSV file
 */
function writeCsv(leads, outputDir = "./output") {
  fs.mkdirSync(outputDir, { recursive: true });

  const now = new Date();
  const investigatedAt = formatDisplayTimestamp(now);
  const filePath = path.join(outputDir, `lead_list_${formatFileStamp(now)}.csv`);

  const lines = [HEADERS.map(escapeCsvField).join(",")];
  for (const lead of leads) {
    lines.push(
      [
        lead.name,
        lead.businessType,
        lead.address,
        lead.website,
        lead.instagram,
        lead.website ? "あり" : "HPなし",
        lead.score,
        lead.reason,
        lead.sourceUrl,
        investigatedAt,
      ]
        .map(escapeCsvField)
        .join(",")
    );
  }

  // UTF-8 BOM so Excel on Windows/macOS opens Japanese text correctly.
  const BOM = String.fromCharCode(0xfeff);
  fs.writeFileSync(filePath, BOM + lines.join("\r\n") + "\r\n", "utf8");
  return filePath;
}

module.exports = { writeCsv, HEADERS };
