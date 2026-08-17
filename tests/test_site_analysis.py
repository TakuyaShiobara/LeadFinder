import pytest
from bs4 import BeautifulSoup

from app.site_analysis.analyzer import _analyze_html, analyze_site

MODERN_HTML = """
<html><head>
<meta name="viewport" content="width=device-width, initial-scale=1.0">
</head><body>
<p>Copyright 2026 Example Shop</p>
<form action="/contact"><input type="text"></form>
<a href="https://www.instagram.com/example_shop/">Instagram</a>
</body></html>
"""

LEGACY_HTML = """
<html><head></head><body>
<font size="4">ようこそ</font>
<table><tr><td>1</td></tr></table>
<table><tr><td>2</td></tr></table>
<table><tr><td>3</td></tr></table>
<marquee>SALE中!</marquee>
<p>Copyright 2005 Example Shop All Rights Reserved</p>
</body></html>
"""

NO_SIGNAL_HTML = "<html><head></head><body><p>ようこそ</p></body></html>"


def test_modern_site_detected_as_new_and_mobile_friendly():
    soup = BeautifulSoup(MODERN_HTML, "html.parser")
    result = _analyze_html(soup, https="対応")
    assert result.mobile_friendly == "対応"
    assert result.is_outdated == "新しい"
    assert result.has_contact == "あり"
    assert result.instagram_url == "https://www.instagram.com/example_shop/"


def test_legacy_site_detected_as_outdated_and_not_mobile_friendly():
    soup = BeautifulSoup(LEGACY_HTML, "html.parser")
    result = _analyze_html(soup, https="対応")
    assert result.mobile_friendly == "非対応"
    assert result.is_outdated == "古い"


def test_ambiguous_site_reports_unknown_outdated_status():
    soup = BeautifulSoup(NO_SIGNAL_HTML, "html.parser")
    result = _analyze_html(soup, https="対応")
    assert result.is_outdated == "不明"
    assert result.has_contact == "なし"
    assert result.instagram_url == ""


async def test_analyze_site_returns_no_site_when_website_empty():
    result = await analyze_site("")
    assert result.has_site is False


async def test_analyze_site_mock_mode_profiles():
    old = await analyze_site("https://example.jp/a?mock_profile=old")
    assert old.is_outdated == "古い"
    assert old.mobile_friendly == "非対応"

    modern = await analyze_site("https://example.jp/b?mock_profile=modern")
    assert modern.is_outdated == "新しい"
    assert modern.mobile_friendly == "対応"
    assert modern.instagram_url != ""
