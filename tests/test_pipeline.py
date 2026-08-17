from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_auth_status_in_mock_mode():
    resp = client.get("/api/auth/status")
    assert resp.status_code == 200
    assert resp.json() == {"authenticated": True, "mock_mode": True}


def test_spreadsheets_list_in_mock_mode():
    resp = client.get("/api/spreadsheets")
    assert resp.status_code == 200
    sheets = resp.json()["spreadsheets"]
    assert len(sheets) >= 1
    assert all("id" in s and "name" in s for s in sheets)


def test_collect_requires_spreadsheet_id():
    resp = client.post(
        "/api/collect",
        json={"area": "中野区", "business_type": "カフェ", "count": 5, "spreadsheet_id": ""},
    )
    assert resp.status_code == 400


def test_collect_full_pipeline_and_dedup_on_rerun():
    payload = {"area": "中野区", "business_type": "カフェ", "count": 10, "spreadsheet_id": "mock-spreadsheet-001"}

    first = client.post("/api/collect", json=payload)
    assert first.status_code == 200
    first_body = first.json()
    assert first_body["investigated_count"] == 10
    assert first_body["new_count"] == 10
    assert first_body["skipped_duplicate_count"] == 0

    second = client.post("/api/collect", json=payload)
    assert second.status_code == 200
    second_body = second.json()
    assert second_body["investigated_count"] == 10
    assert second_body["new_count"] == 0
    assert second_body["skipped_duplicate_count"] == 10


def test_collect_result_written_sorted_by_priority_desc():
    payload = {"area": "新宿区", "business_type": "美容室", "count": 8, "spreadsheet_id": "mock-spreadsheet-002"}
    resp = client.post("/api/collect", json=payload)
    assert resp.status_code == 200

    from app.sheets.client import _load_mock_store

    store = _load_mock_store()
    rows = store["mock-spreadsheet-002"]["rows"]
    scores = [int(row[10]) for row in rows]
    assert scores == sorted(scores, reverse=True)


def test_collect_clamps_count_to_max():
    payload = {"area": "渋谷区", "business_type": "居酒屋", "count": 999, "spreadsheet_id": "mock-spreadsheet-003"}
    resp = client.post("/api/collect", json=payload)
    assert resp.status_code == 200
    assert resp.json()["investigated_count"] == 60
