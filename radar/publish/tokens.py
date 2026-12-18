"""토큰 보관·갱신. 레포 밖 ~/.config/radar/tokens.json(권한 600)에만 둔다.

앱 자격(클라이언트 ID·비밀)은 환경 변수로만 받는다:
  YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET
  TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET
  X_CLIENT_ID, X_CLIENT_SECRET(기밀 클라이언트일 때만)
"""

from __future__ import annotations

import base64
import json
import os
import time
import urllib.parse
from pathlib import Path

from . import http
from .base import PublishError

REFRESH_MARGIN_SEC = 300
TOKEN_URLS = {
    "YouTube": "https://oauth2.googleapis.com/token",
    "틱톡": "https://open.tiktokapis.com/v2/oauth/token/",
    "X": "https://api.x.com/2/oauth2/token",
}


def tokens_path() -> Path:
    return Path(os.environ.get("RADAR_TOKENS") or Path.home() / ".config" / "radar" / "tokens.json")


def load(path: Path | None = None) -> dict:
    path = path or tokens_path()
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def save(data: dict, path: Path | None = None) -> None:
    path = path or tokens_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(path)


def _env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise PublishError(f"환경 변수 {name}가 필요해요")
    return value


def with_expiry(token: dict, now: float) -> dict:
    """토큰 응답에 만료 시각(expires_at)을 붙인 새 dict."""
    out = dict(token)
    if "expires_in" in token:
        out["expires_at"] = now + float(token["expires_in"])
    return out


def needs_refresh(entry: dict, now: float) -> bool:
    expires_at = entry.get("expires_at")
    return expires_at is not None and now >= float(expires_at) - REFRESH_MARGIN_SEC


def refresh_request(platform: str, refresh_token: str) -> tuple[dict, bytes]:
    """갱신 요청의 헤더와 본문(form). 플랫폼마다 필드 이름이 다르다."""
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    form = {"grant_type": "refresh_token", "refresh_token": refresh_token}
    if platform == "YouTube":
        form |= {"client_id": _env("YOUTUBE_CLIENT_ID"), "client_secret": _env("YOUTUBE_CLIENT_SECRET")}
    elif platform == "틱톡":
        form |= {"client_key": _env("TIKTOK_CLIENT_KEY"), "client_secret": _env("TIKTOK_CLIENT_SECRET")}
    elif platform == "X":
        client_id = _env("X_CLIENT_ID")
        secret = os.environ.get("X_CLIENT_SECRET", "").strip()
        if secret:
            basic = base64.b64encode(f"{client_id}:{secret}".encode()).decode()
            headers["Authorization"] = f"Basic {basic}"
        else:
            form["client_id"] = client_id
    else:
        raise PublishError(f"{platform}은 자동 갱신이 없어요")
    return headers, urllib.parse.urlencode(form).encode()


def access_token(platform: str, request=http.request, path: Path | None = None,
                 now: float | None = None) -> str:
    """저장된 토큰을 꺼내고, 곧 만료면 갱신해 저장한 뒤 돌려준다."""
    now = time.time() if now is None else now
    data = load(path)
    entry = data.get(platform)
    if not isinstance(entry, dict) or not entry.get("access_token"):
        raise PublishError(f"{platform} 로그인이 필요해요: python -m radar.publish.auth {platform}")
    if not needs_refresh(entry, now):
        return entry["access_token"]
    if not entry.get("refresh_token"):
        raise PublishError(f"{platform} 토큰이 만료됐어요. 다시 로그인하세요")
    headers, body = refresh_request(platform, entry["refresh_token"])
    resp = request("POST", TOKEN_URLS[platform], headers=headers, data=body)
    fresh = resp.json()
    if resp.status != 200 or not fresh.get("access_token"):
        raise PublishError(f"{platform} 토큰 갱신 실패: {http.error_text(resp)}")
    merged = with_expiry({**entry, **fresh}, now)
    save({**data, platform: merged}, path)
    return merged["access_token"]
