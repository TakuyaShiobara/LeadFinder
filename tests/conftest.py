import os

import pytest

from app.config import get_settings


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path, monkeypatch):
    """Force MOCK_MODE and redirect all local file paths into a per-test
    tmp dir, so tests never touch the repo's real data/ directory and never
    leak state between tests."""

    monkeypatch.setenv("MOCK_MODE", "true")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "leadfinder.db"))
    monkeypatch.setenv("TOKEN_STORE_PATH", str(tmp_path / "token.json"))
    monkeypatch.setenv("MOCK_SHEET_STORE_PATH", str(tmp_path / "mock_sheet_store.json"))
    monkeypatch.setenv("GOOGLE_PLACES_API_KEY", "")
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_ID", "")
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_SECRET", "")

    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
