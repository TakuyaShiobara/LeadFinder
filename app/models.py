from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class RawPlace(BaseModel):
    """A single business found by the place-search step."""

    name: str
    business_type: str
    address: str = ""
    phone: str = ""
    website: str = ""
    source_url: str = ""
    is_closed: bool = False


class SiteAnalysis(BaseModel):
    has_site: bool = False
    https: str = "不明"  # "対応" / "非対応" / "不明"
    mobile_friendly: str = "不明"  # "対応" / "非対応" / "不明"
    is_outdated: str = "不明"  # "古い" / "新しい" / "不明"
    has_contact: str = "不明"  # "あり" / "なし" / "不明"
    instagram_url: str = ""


class Lead(BaseModel):
    """A fully-processed sales lead, ready to be written to a spreadsheet."""

    name: str
    business_type: str
    area: str
    address: str = ""
    phone: str = ""
    website: str = ""
    instagram: str = ""
    has_site: str = "不明"
    mobile_friendly: str = "不明"
    site_status: str = "不明"
    priority_score: int = 0
    priority_reason: str = ""
    source_url: str = ""
    investigated_at: str = Field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    def as_row(self) -> list[str]:
        return [
            self.name,
            self.business_type,
            self.area,
            self.address,
            self.phone,
            self.website,
            self.instagram,
            self.has_site,
            self.mobile_friendly,
            self.site_status,
            str(self.priority_score),
            self.priority_reason,
            self.source_url,
            self.investigated_at,
        ]


SHEET_HEADERS = [
    "店舗名",
    "業種",
    "エリア",
    "住所",
    "電話番号",
    "Webサイト",
    "Instagram",
    "HP有無",
    "スマホ対応",
    "HP状態",
    "営業優先度",
    "営業理由",
    "情報元URL",
    "調査日時",
]


class CollectRequest(BaseModel):
    area: str
    business_type: str
    count: int = 20
    spreadsheet_id: str


class CollectResult(BaseModel):
    investigated_count: int
    new_count: int
    skipped_duplicate_count: int
    spreadsheet_id: str
    spreadsheet_url: str = ""
    message: str
