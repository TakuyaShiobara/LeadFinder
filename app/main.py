from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.db import history
from app.dedupe import dedupe_key
from app.models import CollectRequest, CollectResult, Lead
from app.scoring.rules import score_lead
from app.search.places import search_places
from app.sheets import auth as sheets_auth
from app.sheets import client as sheets_client
from app.sheets.client import SheetsAuthRequiredError
from app.site_analysis.analyzer import analyze_site

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="LeadFinder - ホームページ制作営業先収集ツール")

STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

_SITE_ANALYSIS_CONCURRENCY = 8
_MAX_COUNT = 60


@app.get("/")
async def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/config")
async def api_config():
    settings = get_settings()
    return {"mock_mode": settings.MOCK_MODE, "max_count": _MAX_COUNT}


@app.get("/api/auth/status")
async def auth_status():
    settings = get_settings()
    if settings.MOCK_MODE:
        return {"authenticated": True, "mock_mode": True}
    return {"authenticated": sheets_auth.is_authenticated(), "mock_mode": False}


@app.get("/api/auth/login")
async def auth_login():
    settings = get_settings()
    if settings.MOCK_MODE:
        raise HTTPException(status_code=400, detail="MOCK_MODEではGoogle認証は不要です。")
    try:
        url = sheets_auth.build_authorization_url()
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return RedirectResponse(url)


@app.get("/api/auth/callback")
async def auth_callback(code: str = Query(...), state: str = Query(...)):
    try:
        sheets_auth.handle_callback(code, state)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return RedirectResponse("/?auth=success")


@app.get("/api/auth/logout")
async def auth_logout():
    sheets_auth.logout()
    return {"ok": True}


@app.get("/api/spreadsheets")
async def api_spreadsheets():
    try:
        sheets = await asyncio.to_thread(sheets_client.list_spreadsheets)
    except SheetsAuthRequiredError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 - surface Google API errors to the UI
        raise HTTPException(status_code=502, detail=f"スプレッドシート一覧の取得に失敗しました: {exc}") from exc
    return {"spreadsheets": sheets}


@app.post("/api/collect", response_model=CollectResult)
async def api_collect(req: CollectRequest):
    if not req.area.strip() or not req.business_type.strip():
        raise HTTPException(status_code=400, detail="エリアと業種は必須です。")
    if not req.spreadsheet_id.strip():
        raise HTTPException(status_code=400, detail="出力先のスプレッドシートを指定してください。")

    count = max(1, min(req.count, _MAX_COUNT))

    try:
        raw_places = await search_places(req.area, req.business_type, count)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"店舗検索に失敗しました: {exc}") from exc

    semaphore = asyncio.Semaphore(_SITE_ANALYSIS_CONCURRENCY)

    async def _analyze(place):
        async with semaphore:
            try:
                return await analyze_site(place.website)
            except Exception as exc:  # noqa: BLE001 - never let one bad site kill the whole run
                logger.warning("サイト調査に失敗しました website=%s error=%s", place.website, exc)
                from app.models import SiteAnalysis

                return SiteAnalysis(has_site=bool(place.website))

    analyses = await asyncio.gather(*[_analyze(p) for p in raw_places])

    leads: list[Lead] = []
    for place, analysis in zip(raw_places, analyses):
        score, reason = score_lead(place, analysis)
        leads.append(
            Lead(
                name=place.name,
                business_type=place.business_type,
                area=req.area,
                address=place.address,
                phone=place.phone,
                website=place.website,
                instagram=analysis.instagram_url,
                has_site="あり" if analysis.has_site else "なし",
                mobile_friendly=analysis.mobile_friendly if analysis.has_site else "",
                site_status=analysis.is_outdated if analysis.has_site else "",
                priority_score=score,
                priority_reason=reason,
                source_url=place.source_url,
            )
        )

    leads.sort(key=lambda lead: lead.priority_score, reverse=True)
    rows = [lead.as_row() for lead in leads]
    keys = [
        dedupe_key(website=lead.website, phone=lead.phone, name=lead.name, address=lead.address) for lead in leads
    ]

    try:
        new_count, skipped_count = await asyncio.to_thread(
            sheets_client.write_leads, req.spreadsheet_id, rows, keys
        )
    except SheetsAuthRequiredError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    await asyncio.to_thread(
        history.record_run,
        req.area,
        req.business_type,
        count,
        len(leads),
        new_count,
        skipped_count,
        req.spreadsheet_id,
    )

    message = f"{len(leads)}件調査しました。{new_count}件を新規登録しました。（重複スキップ: {skipped_count}件）"
    return CollectResult(
        investigated_count=len(leads),
        new_count=new_count,
        skipped_duplicate_count=skipped_count,
        spreadsheet_id=req.spreadsheet_id,
        spreadsheet_url=sheets_client.spreadsheet_url(req.spreadsheet_id),
        message=message,
    )
