"""처음 한 번 로그인해서 토큰 저장 (맥에서).

  python -m radar.publish.auth YouTube      # 브라우저가 열리고, 허용하면 토큰 저장
  python -m radar.publish.auth 틱톡
  python -m radar.publish.auth X
  python -m radar.publish.auth 인스타 --token <장기 토큰> --user-id <IG 사용자 ID> [--graph-host graph.instagram.com]

각 개발자 콘솔의 리디렉션 주소에 http://127.0.0.1:8770/callback 을 등록해야 한다.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import http.server
import secrets
import sys
import time
import urllib.parse
import webbrowser

from . import http as rhttp
from . import tokens
from .base import PublishError

PORT = 8770
REDIRECT = f"http://127.0.0.1:{PORT}/callback"
AUTH = {
    "YouTube": ("https://accounts.google.com/o/oauth2/v2/auth", "YOUTUBE_CLIENT_ID", "client_id",
                "https://www.googleapis.com/auth/youtube.upload"),
    "틱톡": ("https://www.tiktok.com/v2/auth/authorize/", "TIKTOK_CLIENT_KEY", "client_key",
            "user.info.basic,video.publish"),
    "X": ("https://x.com/i/oauth2/authorize", "X_CLIENT_ID", "client_id",
          "tweet.read tweet.write users.read media.write offline.access"),
}


def pkce_pair(platform: str = "YouTube") -> tuple[str, str]:
    """(verifier, S256 challenge). 틱톡 데스크톱은 SHA256을 hex로, 나머지는 표준 base64url."""
    verifier = secrets.token_urlsafe(64)[:96]
    digest = hashlib.sha256(verifier.encode())
    if platform == "틱톡":
        return verifier, digest.hexdigest()
    return verifier, base64.urlsafe_b64encode(digest.digest()).rstrip(b"=").decode()


def auth_url(platform: str, client_id: str, state: str, challenge: str) -> str:
    base, _, id_field, scope = AUTH[platform]
    params = {id_field: client_id, "redirect_uri": REDIRECT, "response_type": "code",
              "scope": scope, "state": state, "code_challenge": challenge,
              "code_challenge_method": "S256"}
    if platform == "YouTube":
        params |= {"access_type": "offline", "prompt": "consent"}
    return f"{base}?{urllib.parse.urlencode(params)}"


def exchange_form(platform: str, code: str, verifier: str) -> dict:
    form = {"grant_type": "authorization_code", "code": code, "redirect_uri": REDIRECT,
            "code_verifier": verifier}
    if platform == "YouTube":
        form |= {"client_id": tokens._env("YOUTUBE_CLIENT_ID"),
                 "client_secret": tokens._env("YOUTUBE_CLIENT_SECRET")}
    elif platform == "틱톡":
        form |= {"client_key": tokens._env("TIKTOK_CLIENT_KEY"),
                 "client_secret": tokens._env("TIKTOK_CLIENT_SECRET")}
    return form


def _wait_for_code(state: str) -> str:
    box: dict = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if query.get("state", [""])[0] == state:
                box["code"] = query.get("code", [""])[0]
                box["error"] = query.get("error", [""])[0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write("로그인 처리 끝. 이 창을 닫아도 됩니다.".encode())

        def log_message(self, *args):
            pass

    with http.server.HTTPServer(("127.0.0.1", PORT), Handler) as server:
        server.timeout = 300
        while "code" not in box:
            server.handle_request()
    if box.get("error") or not box.get("code"):
        raise PublishError(f"로그인 거부 또는 실패: {box.get('error')}")
    return box["code"]


def login(platform: str) -> None:
    _, env_name, _, _ = AUTH[platform]
    client_id = tokens._env(env_name)
    verifier, challenge = pkce_pair(platform)
    state = secrets.token_urlsafe(16)
    url = auth_url(platform, client_id, state, challenge)
    print(f"브라우저에서 허용해 주세요:\n{url}")
    webbrowser.open(url)
    code = _wait_for_code(state)
    form = exchange_form(platform, code, verifier)
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    if platform == "X":
        # 기밀 클라이언트면 Basic 인증, 아니면 client_id를 본문에 (갱신과 같은 규칙)
        x_headers, _ = tokens.refresh_request("X", "")
        headers |= x_headers
        if "Authorization" not in x_headers:
            form["client_id"] = client_id
    resp = rhttp.request("POST", tokens.TOKEN_URLS[platform], headers=headers,
                         data=urllib.parse.urlencode(form).encode())
    token = resp.json()
    if resp.status != 200 or not token.get("access_token"):
        raise PublishError(f"토큰 받기 실패: {rhttp.error_text(resp)}")
    data = tokens.load()
    tokens.save({**data, platform: tokens.with_expiry(token, time.time())})
    print(f"{platform} 토큰 저장: {tokens.tokens_path()}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="게시용 로그인(토큰 저장)")
    parser.add_argument("platform", choices=["YouTube", "틱톡", "X", "인스타"])
    parser.add_argument("--token", help="인스타 장기 액세스 토큰")
    parser.add_argument("--user-id", help="인스타 사용자 ID")
    parser.add_argument("--graph-host", default="graph.facebook.com")
    args = parser.parse_args(argv)
    try:
        if args.platform == "인스타":
            if not args.token or not args.user_id:
                raise PublishError("인스타는 --token 과 --user-id 가 필요해요")
            data = tokens.load()
            tokens.save({**data, "인스타": {"access_token": args.token, "user_id": args.user_id,
                                          "graph_host": args.graph_host}})
            print(f"인스타 토큰 저장: {tokens.tokens_path()}")
        else:
            login(args.platform)
    except PublishError as exc:
        print(f"[오류] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
