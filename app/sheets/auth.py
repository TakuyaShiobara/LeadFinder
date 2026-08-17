"""Google OAuth 2.0 (web flow) for Sheets + Drive access.

The very first run redirects the user to Google's consent screen; after
that the refresh token is cached on disk (TOKEN_STORE_PATH) so the app
never needs to show the consent screen again unless access is revoked.
"""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow

from app.config import get_settings

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive.metadata.readonly",
]

# In-memory store of outstanding OAuth "state" values. This tool is a
# single-user local app (not a multi-tenant web service), so a process-local
# dict is sufficient CSRF protection for the login -> callback round trip.
_pending_states: set[str] = set()


def _client_config() -> dict:
    settings = get_settings()
    if not settings.GOOGLE_OAUTH_CLIENT_ID or not settings.GOOGLE_OAUTH_CLIENT_SECRET:
        raise RuntimeError(
            "GOOGLE_OAUTH_CLIENT_ID / GOOGLE_OAUTH_CLIENT_SECRET が設定されていません。.env を確認してください。"
        )
    return {
        "web": {
            "client_id": settings.GOOGLE_OAUTH_CLIENT_ID,
            "client_secret": settings.GOOGLE_OAUTH_CLIENT_SECRET,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [settings.GOOGLE_OAUTH_REDIRECT_URI],
        }
    }


def build_authorization_url() -> str:
    settings = get_settings()
    flow = Flow.from_client_config(_client_config(), scopes=SCOPES, redirect_uri=settings.GOOGLE_OAUTH_REDIRECT_URI)
    auth_url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    _pending_states.add(state)
    return auth_url


def handle_callback(code: str, state: str) -> None:
    if state not in _pending_states:
        raise ValueError("不正な state パラメータです。認証をやり直してください。")
    _pending_states.discard(state)

    settings = get_settings()
    flow = Flow.from_client_config(_client_config(), scopes=SCOPES, redirect_uri=settings.GOOGLE_OAUTH_REDIRECT_URI)
    flow.fetch_token(code=code)
    _save_credentials(flow.credentials)


def _token_path() -> Path:
    return Path(get_settings().TOKEN_STORE_PATH)


def _save_credentials(creds: Credentials) -> None:
    path = _token_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(creds.to_json(), encoding="utf-8")
    try:
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass


def load_credentials() -> Credentials | None:
    path = _token_path()
    if not path.exists():
        return None

    data = json.loads(path.read_text(encoding="utf-8"))
    creds = Credentials.from_authorized_user_info(data, SCOPES)

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
        except RefreshError:
            return None
        _save_credentials(creds)

    return creds


def is_authenticated() -> bool:
    creds = load_credentials()
    return bool(creds and creds.valid)


def logout() -> None:
    path = _token_path()
    if path.exists():
        path.unlink()
