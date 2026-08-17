"use strict";

// Union-Find dedupe: two mentions are merged into the same shop if they
// share ANY identifying key, checked in priority order per spec:
// 1. WebサイトURL  2. Instagram URL  3. 店舗名＋住所  4. 店舗名
// Using union-find (rather than a single best key per record) lets us
// correctly merge partial records coming from different search hits --
// e.g. a portal mention (name+address only) and an Instagram mention
// (name+instagram only) for the very same shop.

class DisjointSet {
  constructor(n) {
    this.parent = Array.from({ length: n }, (_, i) => i);
  }
  find(x) {
    while (this.parent[x] !== x) {
      this.parent[x] = this.parent[this.parent[x]];
      x = this.parent[x];
    }
    return x;
  }
  union(a, b) {
    const ra = this.find(a);
    const rb = this.find(b);
    if (ra !== rb) this.parent[ra] = rb;
  }
}

function normalizeWebsite(url) {
  if (!url) return "";
  try {
    const u = new URL(url);
    const host = u.hostname.replace(/^www\./, "").toLowerCase();
    const path = u.pathname.replace(/\/+$/, "");
    return `${host}${path}`;
  } catch {
    return url.trim().toLowerCase();
  }
}

function normalizeInstagram(url) {
  if (!url) return "";
  try {
    const u = new URL(url);
    const handle = u.pathname.replace(/^\/+|\/+$/g, "").split("/")[0];
    return handle.toLowerCase();
  } catch {
    return url.trim().toLowerCase();
  }
}

function normalizeText(text) {
  if (!text) return "";
  return text.replace(/\s+/g, "").replace(/[　]/g, "").toLowerCase();
}

function candidateKeys(candidate) {
  const keys = [];
  const website = normalizeWebsite(candidate.website);
  if (website) keys.push(`web:${website}`);
  const instagram = normalizeInstagram(candidate.instagram);
  if (instagram) keys.push(`ig:${instagram}`);
  const name = normalizeText(candidate.name);
  const address = normalizeText(candidate.address);
  if (name && address) keys.push(`na:${name}|${address}`);
  if (name) keys.push(`n:${name}`);
  return keys;
}

function pickPreferred(members, field) {
  const withWebsite = members.find((m) => m.website);
  if (withWebsite && withWebsite[field]) return withWebsite[field];
  const withInstagram = members.find((m) => m.instagram);
  if (withInstagram && withInstagram[field]) return withInstagram[field];
  const withValue = members.find((m) => m[field]);
  return withValue ? withValue[field] : members[0][field];
}

/**
 * @param {Array} candidates raw (pre-dedupe) candidate mentions
 * @returns {{merged: Array, duplicatesRemoved: number}}
 */
function dedupeCandidates(candidates) {
  const dsu = new DisjointSet(candidates.length);
  const keyToIndex = new Map();

  candidates.forEach((candidate, idx) => {
    for (const key of candidateKeys(candidate)) {
      if (keyToIndex.has(key)) {
        dsu.union(idx, keyToIndex.get(key));
      } else {
        keyToIndex.set(key, idx);
      }
    }
  });

  const groups = new Map();
  candidates.forEach((candidate, idx) => {
    const root = dsu.find(idx);
    if (!groups.has(root)) groups.set(root, []);
    groups.get(root).push(candidate);
  });

  const merged = [];
  for (const members of groups.values()) {
    merged.push({
      name: pickPreferred(members, "name"),
      businessType: members[0].businessType,
      address: pickPreferred(members, "address") || "",
      website: pickPreferred(members, "website") || "",
      instagram: pickPreferred(members, "instagram") || "",
      sourceUrl: pickPreferred(members, "sourceUrl"),
    });
  }

  return { merged, duplicatesRemoved: candidates.length - merged.length };
}

module.exports = { dedupeCandidates, normalizeWebsite, normalizeInstagram, normalizeText };
