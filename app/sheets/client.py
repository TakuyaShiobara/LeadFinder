"""Google Sheets / Drive access, plus a file-backed mock used when
MOCK_MODE=true so the whole pipeline can be exercised without any Google
credentials.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from app.config import get_settings
from app.models import SHEET_HEADERS
from app.sheets import auth

logger = logging.getLogger(__name__)

DRIVE_LIST_QUERY = "mimeType='application/vnd.google-apps.spreadsheet' and trashed=false and 'me' in owners"


class SheetsAuthRequiredError(RuntimeError):
    """Raised when a Sheets/Drive operation is attempted without valid OAuth credentials."""


def spreadsheet_url(spreadsheet_id: str) -> str:
    return f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit"


def list_spreadsheets() -> list[dict]:
    settings = get_settings()
    if settings.MOCK_MODE:
        return _mock_list_spreadsheets()

    service = _drive_service()
    files: list[dict] = []
    page_token = None
    while True:
        resp = (
            service.files()
            .list(
                q=DRIVE_LIST_QUERY,
                fields="nextPageToken, files(id, name)",
                pageToken=page_token,
                pageSize=100,
                spaces="drive",
            )
            .execute()
        )
        files.extend(resp.get("files", []))
        page_token = resp.get("nextPageToken")
        if not page_token:
            break
    return [{"id": f["id"], "name": f["name"]} for f in files]


def write_leads(spreadsheet_id: str, new_rows: list[list[str]], dedupe_keys_of_new: list[str]) -> tuple[int, int]:
    """Merges `new_rows` into the target spreadsheet, skipping any that
    duplicate an existing row (by dedupe key), and rewrites the data range
    sorted by priority score (column K, 0-indexed 10) descending.

    Returns (new_count, skipped_duplicate_count).
    """

    settings = get_settings()
    if settings.MOCK_MODE:
        return _mock_write_leads(spreadsheet_id, new_rows, dedupe_keys_of_new)
    return _live_write_leads(spreadsheet_id, new_rows, dedupe_keys_of_new)


# ---------------------------------------------------------------------------
# Live implementation
# ---------------------------------------------------------------------------


def _credentials():
    creds = auth.load_credentials()
    if not creds or not creds.valid:
        raise SheetsAuthRequiredError("Googleアカウントで認証されていません。先に認証を行ってください。")
    return creds


def _drive_service():
    return build("drive", "v3", credentials=_credentials(), cache_discovery=False)


def _sheets_service():
    return build("sheets", "v4", credentials=_credentials(), cache_discovery=False)


def _first_sheet_title(service, spreadsheet_id: str) -> str:
    meta = service.spreadsheets().get(spreadsheetId=spreadsheet_id, fields="sheets.properties.title").execute()
    sheets = meta.get("sheets", [])
    if not sheets:
        raise RuntimeError("スプレッドシートにシートが見つかりません。")
    return sheets[0]["properties"]["title"]


def _live_write_leads(spreadsheet_id: str, new_rows: list[list[str]], dedupe_keys_of_new: list[str]) -> tuple[int, int]:
    from app.dedupe import dedupe_key

    service = _sheets_service()
    try:
        sheet_title = _first_sheet_title(service, spreadsheet_id)

        header_resp = service.spreadsheets().values().get(
            spreadsheetId=spreadsheet_id, range=f"'{sheet_title}'!A1:N1"
        ).execute()
        if not header_resp.get("values"):
            service.spreadsheets().values().update(
                spreadsheetId=spreadsheet_id,
                range=f"'{sheet_title}'!A1:N1",
                valueInputOption="RAW",
                body={"values": [SHEET_HEADERS]},
            ).execute()

        existing_resp = service.spreadsheets().values().get(
            spreadsheetId=spreadsheet_id, range=f"'{sheet_title}'!A2:N"
        ).execute()
        existing_rows = existing_resp.get("values", [])
    except HttpError as exc:
        raise RuntimeError(f"Google Sheets APIの呼び出しに失敗しました: {exc}") from exc

    existing_keys = {
        dedupe_key(
            website=row[5] if len(row) > 5 else "",
            phone=row[4] if len(row) > 4 else "",
            name=row[0] if len(row) > 0 else "",
            address=row[3] if len(row) > 3 else "",
        )
        for row in existing_rows
    }
    existing_keys.discard("")

    combined = list(existing_rows)
    new_count = 0
    seen_this_batch: set[str] = set()
    for row, key in zip(new_rows, dedupe_keys_of_new):
        if key and (key in existing_keys or key in seen_this_batch):
            continue
        combined.append(row)
        new_count += 1
        if key:
            seen_this_batch.add(key)

    combined.sort(key=_priority_of_row, reverse=True)

    try:
        service.spreadsheets().values().update(
            spreadsheetId=spreadsheet_id,
            range=f"'{sheet_title}'!A2:N{1 + max(len(combined), 1)}",
            valueInputOption="RAW",
            body={"values": combined if combined else [[""] * len(SHEET_HEADERS)]},
        ).execute()
    except HttpError as exc:
        raise RuntimeError(f"Google Sheetsへの書き込みに失敗しました: {exc}") from exc

    skipped = len(new_rows) - new_count
    return new_count, skipped


def _priority_of_row(row: list[str]) -> int:
    try:
        return int(row[10])
    except (IndexError, ValueError):
        return 0


# ---------------------------------------------------------------------------
# Mock implementation (MOCK_MODE=true) -- file-backed so dedupe can be
# verified across repeated runs without any Google credentials.
# ---------------------------------------------------------------------------


def _mock_store_path() -> Path:
    return Path(get_settings().MOCK_SHEET_STORE_PATH)


def _mock_list_spreadsheets() -> list[dict]:
    return [
        {"id": "mock-spreadsheet-001", "name": "【モック】営業リスト_中野区カフェ"},
        {"id": "mock-spreadsheet-002", "name": "【モック】営業リスト_全国美容室"},
    ]


def _load_mock_store() -> dict:
    path = _mock_store_path()
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def _save_mock_store(store: dict) -> None:
    path = _mock_store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(store, ensure_ascii=False, indent=2), encoding="utf-8")


def _mock_write_leads(spreadsheet_id: str, new_rows: list[list[str]], dedupe_keys_of_new: list[str]) -> tuple[int, int]:
    store = _load_mock_store()
    sheet = store.setdefault(spreadsheet_id, {"headers": SHEET_HEADERS, "rows": [], "keys": []})

    existing_keys = set(sheet.get("keys", []))
    combined_rows = list(sheet.get("rows", []))
    combined_keys = list(sheet.get("keys", []))

    new_count = 0
    seen_this_batch: set[str] = set()
    for row, key in zip(new_rows, dedupe_keys_of_new):
        if key and (key in existing_keys or key in seen_this_batch):
            continue
        combined_rows.append(row)
        combined_keys.append(key)
        new_count += 1
        if key:
            seen_this_batch.add(key)

    paired = list(zip(combined_rows, combined_keys))
    paired.sort(key=lambda pair: _priority_of_row(pair[0]), reverse=True)
    sheet["rows"] = [p[0] for p in paired]
    sheet["keys"] = [p[1] for p in paired]

    store[spreadsheet_id] = sheet
    _save_mock_store(store)

    skipped = len(new_rows) - new_count
    logger.info("[MOCK] wrote %d new rows (%d skipped as duplicates) to spreadsheet_id=%s", new_count, skipped, spreadsheet_id)
    return new_count, skipped
