"""Best-effort inspection of a business's website.

When a website URL is available we fetch its homepage and look for a handful
of cheap, reliable signals (HTTPS, a mobile viewport tag, obviously legacy
markup, a contact form/link, an Instagram link). Anything we can't determine
confidently is reported as "不明" per the spec, rather than guessed.
"""

from __future__ import annotations

import logging
import re
from urllib.parse import parse_qs, urlparse

import httpx
from bs4 import BeautifulSoup

from app.config import get_settings
from app.models import SiteAnalysis

logger = logging.getLogger(__name__)

_REQUEST_TIMEOUT = 8.0
_USER_AGENT = (
    "Mozilla/5.0 (compatible; LeadFinderBot/1.0; "
    "+https://example.invalid/leadfinder-bot) site-inspection"
)

_CONTACT_HREF_KEYWORDS = ("contact", "inquiry", "toiawase", "otoiawase", "form")
_CONTACT_TEXT_KEYWORDS = ("お問い合わせ", "お問合せ", "お問合わせ", "ご相談", "contact")
_LEGACY_TAGS = ("marquee", "blink", "frameset")
_CURRENT_YEAR = 2026


async def analyze_site(website: str) -> SiteAnalysis:
    if not website:
        return SiteAnalysis(has_site=False)

    settings = get_settings()
    if settings.MOCK_MODE:
        return _analyze_mock(website)

    try:
        async with httpx.AsyncClient(
            timeout=_REQUEST_TIMEOUT,
            follow_redirects=True,
            headers={"User-Agent": _USER_AGENT},
        ) as client:
            resp = await client.get(website)
    except (httpx.HTTPError, httpx.InvalidURL) as exc:
        logger.info("サイトへの接続に失敗しました website=%s error=%s", website, exc)
        return SiteAnalysis(has_site=True, https="不明", mobile_friendly="不明", is_outdated="不明", has_contact="不明")

    https = "対応" if str(resp.url).lower().startswith("https://") else "非対応"

    content_type = resp.headers.get("content-type", "")
    if "text/html" not in content_type and content_type:
        return SiteAnalysis(has_site=True, https=https, mobile_friendly="不明", is_outdated="不明", has_contact="不明")

    soup = BeautifulSoup(resp.text, "html.parser")
    return _analyze_html(soup, https)


def _analyze_html(soup: BeautifulSoup, https: str) -> SiteAnalysis:
    mobile_friendly = "対応" if _has_viewport_tag(soup) else "非対応"
    is_outdated = _looks_outdated(soup, mobile_friendly)
    has_contact = "あり" if _has_contact_path(soup) else "なし"
    instagram_url = _find_instagram_link(soup)

    return SiteAnalysis(
        has_site=True,
        https=https,
        mobile_friendly=mobile_friendly,
        is_outdated=is_outdated,
        has_contact=has_contact,
        instagram_url=instagram_url,
    )


def _has_viewport_tag(soup: BeautifulSoup) -> bool:
    tag = soup.find("meta", attrs={"name": re.compile("^viewport$", re.I)})
    if not tag:
        return False
    content = (tag.get("content") or "").lower()
    return "width=device-width" in content or "width=device-width" in content.replace(" ", "")


def _looks_outdated(soup: BeautifulSoup, mobile_friendly: str) -> str:
    signals = 0

    if mobile_friendly == "非対応":
        signals += 1

    if soup.find(_LEGACY_TAGS):
        signals += 1

    if soup.find("font") or len(soup.find_all("table")) >= 3:
        signals += 1

    if soup.find("object", attrs={"type": re.compile("shockwave-flash", re.I)}) or soup.find("embed", attrs={
        "type": re.compile("shockwave-flash", re.I)
    }):
        signals += 1

    text = soup.get_text(" ", strip=True)
    years = [int(y) for y in re.findall(r"(?:19|20)\d{2}", text)]
    if years:
        latest_year = max(years)
        if latest_year <= _CURRENT_YEAR - 5:
            signals += 1

    if signals >= 2:
        return "古い"
    if signals == 0 and mobile_friendly == "対応":
        return "新しい"
    return "不明"


def _has_contact_path(soup: BeautifulSoup) -> bool:
    if soup.find("form"):
        return True

    for a in soup.find_all("a", href=True):
        href = a["href"].lower()
        if href.startswith("mailto:"):
            return True
        if any(kw in href for kw in _CONTACT_HREF_KEYWORDS):
            return True
        text = a.get_text(strip=True)
        if any(kw in text for kw in _CONTACT_TEXT_KEYWORDS):
            return True
    return False


def _find_instagram_link(soup: BeautifulSoup) -> str:
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "instagram.com" in href.lower():
            return href.split("?")[0]
    return ""


def _analyze_mock(website: str) -> SiteAnalysis:
    """Deterministic, network-free analysis used under MOCK_MODE, driven by
    a `mock_profile` query param embedded by app.search.places._mock_search."""

    query = parse_qs(urlparse(website).query)
    profile = (query.get("mock_profile") or ["modern"])[0]

    if profile == "old":
        return SiteAnalysis(
            has_site=True,
            https="対応",
            mobile_friendly="非対応",
            is_outdated="古い",
            has_contact="なし",
            instagram_url="",
        )
    if profile == "modern":
        return SiteAnalysis(
            has_site=True,
            https="対応",
            mobile_friendly="対応",
            is_outdated="新しい",
            has_contact="あり",
            instagram_url="https://www.instagram.com/mock_modern_shop/",
        )
    if profile == "no_mobile":
        return SiteAnalysis(
            has_site=True,
            https="対応",
            mobile_friendly="非対応",
            is_outdated="不明",
            has_contact="あり",
            instagram_url="",
        )
    if profile == "no_https":
        return SiteAnalysis(
            has_site=True,
            https="非対応",
            mobile_friendly="非対応",
            is_outdated="古い",
            has_contact="不明",
            instagram_url="",
        )
    return SiteAnalysis(has_site=True, https="不明", mobile_friendly="不明", is_outdated="不明", has_contact="不明")
