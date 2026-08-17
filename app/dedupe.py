"""Duplicate detection shared by the mock and real Sheets clients.

Priority order per spec: website URL > phone number > name+address. Each
lead is reduced to a single best-available key (the highest-priority field
it actually has), and two leads are considered the same business if their
keys match exactly.
"""

from __future__ import annotations

import re
from urllib.parse import urlparse


def normalize_website(url: str) -> str:
    if not url:
        return ""
    url = url.strip().lower()
    parsed = urlparse(url if "//" in url else f"//{url}")
    host = parsed.netloc or parsed.path
    host = host.removeprefix("www.")
    path = parsed.path.rstrip("/")
    return f"{host}{path}"


def normalize_phone(phone: str) -> str:
    if not phone:
        return ""
    digits = re.sub(r"\D", "", phone)
    return digits


def normalize_text(value: str) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", "", value.strip().lower())


def dedupe_key(website: str, phone: str, name: str, address: str) -> str:
    """Returns a single type-prefixed key using the highest-priority
    identifier that is actually available, or "" if none of the three are
    usable (in which case the lead can never be matched as a duplicate)."""

    norm_website = normalize_website(website)
    if norm_website:
        return f"web:{norm_website}"

    norm_phone = normalize_phone(phone)
    if norm_phone:
        return f"tel:{norm_phone}"

    norm_name = normalize_text(name)
    norm_address = normalize_text(address)
    if norm_name and norm_address:
        return f"na:{norm_name}|{norm_address}"

    return ""
