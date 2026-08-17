"""Business search via the official Google Places API (Text Search + Place Details).

No scraping of Google Maps is performed here — only the documented REST API,
which is allowed for this kind of lookup under the Google Maps Platform terms
of service (an API key with billing enabled is required from the caller).
"""

from __future__ import annotations

import asyncio
import logging

import httpx

from app.config import get_settings
from app.models import RawPlace

logger = logging.getLogger(__name__)

TEXT_SEARCH_URL = "https://maps.googleapis.com/maps/api/place/textsearch/json"
DETAILS_URL = "https://maps.googleapis.com/maps/api/place/details/json"
MAPS_PLACE_URL = "https://www.google.com/maps/place/?q=place_id:{place_id}"

# The Text Search API returns at most 20 results per page and at most 3 pages
# (60 results total) via next_page_token.
_PAGE_SIZE = 20
_MAX_PAGES = 3
_NEXT_PAGE_TOKEN_DELAY_SECONDS = 2.0


async def search_places(area: str, business_type: str, count: int) -> list[RawPlace]:
    settings = get_settings()
    if settings.MOCK_MODE:
        return _mock_search(area, business_type, count)
    return await _live_search(area, business_type, count, settings.GOOGLE_PLACES_API_KEY)


async def _live_search(area: str, business_type: str, count: int, api_key: str) -> list[RawPlace]:
    if not api_key:
        raise RuntimeError(
            "GOOGLE_PLACES_API_KEY が設定されていません。.env を確認するか、MOCK_MODE=true で実行してください。"
        )

    query = f"{area} {business_type}"
    results: list[dict] = []

    async with httpx.AsyncClient(timeout=15.0) as client:
        page_token: str | None = None
        for _ in range(_MAX_PAGES):
            if len(results) >= count:
                break
            params = {"query": query, "key": api_key, "language": "ja", "region": "jp"}
            if page_token:
                params["pagetoken"] = page_token
                # Google requires a short delay before a next_page_token becomes valid.
                await asyncio.sleep(_NEXT_PAGE_TOKEN_DELAY_SECONDS)

            resp = await client.get(TEXT_SEARCH_URL, params=params)
            resp.raise_for_status()
            data = resp.json()

            status = data.get("status")
            if status not in ("OK", "ZERO_RESULTS"):
                logger.warning("Places Text Search returned status=%s: %s", status, data.get("error_message"))
                break

            results.extend(data.get("results", []))
            page_token = data.get("next_page_token")
            if not page_token:
                break

        results = results[:count]

        detail_tasks = [_fetch_details(client, r.get("place_id", ""), api_key) for r in results]
        details_list = await asyncio.gather(*detail_tasks, return_exceptions=True)

    places: list[RawPlace] = []
    for base, details in zip(results, details_list):
        if isinstance(details, Exception):
            logger.warning("Failed to fetch place details: %s", details)
            details = {}
        place_id = base.get("place_id", "")
        business_status = details.get("business_status") or base.get("business_status", "OPERATIONAL")
        places.append(
            RawPlace(
                name=base.get("name", ""),
                business_type=business_type,
                address=details.get("formatted_address") or base.get("formatted_address", ""),
                phone=details.get("formatted_phone_number", ""),
                website=details.get("website", ""),
                source_url=details.get("url") or MAPS_PLACE_URL.format(place_id=place_id),
                is_closed=business_status != "OPERATIONAL",
            )
        )
    return places


async def _fetch_details(client: httpx.AsyncClient, place_id: str, api_key: str) -> dict:
    if not place_id:
        return {}
    params = {
        "place_id": place_id,
        "fields": "formatted_address,formatted_phone_number,website,url,business_status",
        "key": api_key,
        "language": "ja",
    }
    resp = await client.get(DETAILS_URL, params=params)
    resp.raise_for_status()
    data = resp.json()
    if data.get("status") != "OK":
        return {}
    return data.get("result", {})



# Mock website "profiles" -- encoded into the fake website URL as a query
# string so that app.site_analysis.analyzer can simulate a differentiated
# result for each without making any real network calls. Cycled over the
# requested count so a mock run exercises every branch of the scoring logic.
_MOCK_PROFILES = [
    "none",       # no website at all
    "old",        # outdated design, not mobile friendly, no contact form
    "modern",     # up to date, mobile friendly, has contact form
    "no_mobile",  # otherwise fine site but no mobile support
    "no_https",   # plain http, no viewport tag
    "old",        # weight the sample toward "needs a website" cases
]


def _mock_search(area: str, business_type: str, count: int) -> list[RawPlace]:
    """Deterministic fake data used when MOCK_MODE=true, so the whole pipeline
    (search -> site analysis -> scoring -> sheet write) is exercisable without
    any Google API credentials or network access."""

    places: list[RawPlace] = []
    for i in range(count):
        profile = _MOCK_PROFILES[i % len(_MOCK_PROFILES)]
        idx = i + 1
        name = f"{area}{business_type}店{idx:02d}"
        website = "" if profile == "none" else f"https://www.mock-shop-example.jp/shop{idx:02d}/?mock_profile={profile}"
        places.append(
            RawPlace(
                name=name,
                business_type=business_type,
                address=f"東京都{area} {idx}丁目{idx}-{idx}",
                phone=f"03-0000-{1000 + idx:04d}",
                website=website,
                source_url=f"https://www.google.com/maps/place/?q=place_id:mock_{idx:03d}",
            )
        )
    return places
