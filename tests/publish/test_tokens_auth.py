import json
import urllib.parse

import pytest

from radar.publish import auth, tokens
from radar.publish.base import PublishError

from .conftest import FakeHTTP, ok


def test_fresh_token_used_without_network(tmp_path):
    path = tmp_path / "t.json"
    tokens.save({"YouTube": {"access_token": "a", "expires_at": 10_000}}, path)
    assert tokens.access_token("YouTube", request=FakeHTTP([]), path=path, now=1000) == "a"
    assert oct(path.stat().st_mode & 0o777) == "0o600"


def test_expiring_token_is_refreshed_and_saved(tmp_path, monkeypatch):
    monkeypatch.setenv("TIKTOK_CLIENT_KEY", "k")
    monkeypatch.setenv("TIKTOK_CLIENT_SECRET", "s")
    path = tmp_path / "t.json"
    tokens.save({"틱톡": {"access_token": "old", "refresh_token": "r", "expires_at": 1100}}, path)
    http = FakeHTTP([("POST", "oauth/token", ok({"access_token": "new", "expires_in": 86400,
                                                 "refresh_token": "r2"}))])
    assert tokens.access_token("틱톡", request=http, path=path, now=1000) == "new"
    form = urllib.parse.parse_qs(http.calls[0]["data"].decode())
    assert form["client_key"] == ["k"] and form["refresh_token"] == ["r"]
    saved = json.loads(path.read_text(encoding="utf-8"))["틱톡"]
    assert saved["refresh_token"] == "r2" and saved["expires_at"] == 1000 + 86400


def test_missing_login_tells_command(tmp_path):
    with pytest.raises(PublishError, match="radar.publish.auth"):
        tokens.access_token("X", path=tmp_path / "없음.json")


def test_x_public_client_sends_client_id(monkeypatch):
    monkeypatch.setenv("X_CLIENT_ID", "cid")
    monkeypatch.delenv("X_CLIENT_SECRET", raising=False)
    headers, body = tokens.refresh_request("X", "r")
    assert "Authorization" not in headers and b"client_id=cid" in body


def test_auth_url_has_pkce_and_scope():
    verifier, challenge = auth.pkce_pair()
    assert 43 <= len(verifier) <= 128
    url = auth.auth_url("YouTube", "cid", "st", challenge)
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    assert q["code_challenge"] == [challenge] and q["access_type"] == ["offline"]
    assert q["redirect_uri"] == [auth.REDIRECT] and "youtube.upload" in q["scope"][0]
    tt = urllib.parse.parse_qs(urllib.parse.urlparse(auth.auth_url("틱톡", "k", "s", "c")).query)
    assert tt["client_key"] == ["k"] and "video.publish" in tt["scope"][0]


def test_tiktok_pkce_is_hex():
    import hashlib
    verifier, challenge = auth.pkce_pair("틱톡")
    assert challenge == hashlib.sha256(verifier.encode()).hexdigest()
