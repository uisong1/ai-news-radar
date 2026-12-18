"""Instagram 콘텐츠 게시: 릴스 컨테이너(재개형 업로드) → 처리 확인 → media_publish.

인스타는 비공개 게시가 없어서 공개만 받는다. 시험은 게시 후 앱에서 보관 처리(p7 plan X2).
토큰 항목: {"access_token", "user_id", "graph_host"(기본 graph.facebook.com)}
"""

from __future__ import annotations

import os
import time
import urllib.parse

from . import http
from .base import Post, PublishError, check_video

CAPTION_MAX = 2200
POLL_TRIES = 60
POLL_SEC = 5


def graph_version() -> str:
    return os.environ.get("RADAR_IG_GRAPH_VERSION", "v21.0")


def upload(post: Post, entry: dict, request=http.request, sleep=time.sleep) -> str:
    size = check_video(post)
    if post.privacy != "public":
        raise PublishError("인스타는 비공개·일부 공개 게시가 없어요. 공개를 고르세요")
    token, user_id = entry.get("access_token"), entry.get("user_id")
    if not token or not user_id:
        raise PublishError("인스타 토큰·user_id가 필요해요: python -m radar.publish.auth 인스타")
    base = f"https://{entry.get('graph_host') or 'graph.facebook.com'}/{graph_version()}"
    auth = {"Authorization": f"OAuth {token}"}

    form = urllib.parse.urlencode({"media_type": "REELS", "upload_type": "resumable",
                                   "caption": post.caption[:CAPTION_MAX]}).encode()
    made = request("POST", f"{base}/{user_id}/media", headers={
        **auth, "Content-Type": "application/x-www-form-urlencoded"}, data=form)
    container = made.json().get("id")
    if made.status != 200 or not container:
        raise PublishError(f"릴스 컨테이너 실패: {http.error_text(made)}")

    sent = request("POST", f"https://rupload.facebook.com/ig-api-upload/{graph_version()}/{container}",
                   headers={**auth, "offset": "0", "file_size": str(size)},
                   data=post.video.read_bytes())
    if sent.status != 200 or not sent.json().get("success"):
        raise PublishError(f"영상 업로드 실패: {http.error_text(sent)}")

    for _ in range(POLL_TRIES):
        state = request("GET", f"{base}/{container}?fields=status_code", headers=auth).json()
        code = state.get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise PublishError(f"인스타 처리 실패: {code}")
        sleep(POLL_SEC)
    else:
        raise PublishError("인스타 처리가 끝나지 않음")

    pub = request("POST", f"{base}/{user_id}/media_publish", headers={
        **auth, "Content-Type": "application/x-www-form-urlencoded"},
        data=urllib.parse.urlencode({"creation_id": container}).encode())
    media_id = pub.json().get("id")
    if pub.status != 200 or not media_id:
        raise PublishError(f"게시 실패: {http.error_text(pub)}")
    link = request("GET", f"{base}/{media_id}?fields=permalink", headers=auth).json()
    return link.get("permalink") or f"인스타 게시됨 (id {media_id})"
