"""X API v2: 미디어 청크 업로드(initialize → append → finalize → 상태) → 글 작성.

비용: 글 1개 $0.015, 링크가 들어가면 $0.20 → 캡션에 URL을 넣지 않는 게 기본.
"""

from __future__ import annotations

import re
import time

from . import http
from .base import Post, PublishError, check_video

API = "https://api.x.com/2"
CHUNK = 4 * 1024 * 1024
TEXT_MAX = 280
POLL_TRIES = 60
URL_RE = re.compile(r"https?://\S+")


def tweet_text(caption: str) -> str:
    """링크를 빼고(비용) 280자 안으로."""
    text = re.sub(r"[ \t]+", " ", URL_RE.sub("", caption)).strip()
    return text[:TEXT_MAX]


def upload(post: Post, token: str, request=http.request, sleep=time.sleep) -> str:
    size = check_video(post)
    if post.privacy != "public":
        raise PublishError("X는 공개 글만 있어요. 공개를 고르세요")
    auth = {"Authorization": f"Bearer {token}"}
    init = request("POST", f"{API}/media/upload/initialize", headers=auth, json={
        "media_type": "video/mp4", "total_bytes": size, "media_category": "tweet_video"})
    media_id = (init.json().get("data") or {}).get("id")
    if init.status not in (200, 201, 202) or not media_id:
        raise PublishError(f"미디어 시작 실패: {http.error_text(init)}")
    raw = post.video.read_bytes()
    for index, start in enumerate(range(0, size, CHUNK)):
        body, ctype = http.multipart({"segment_index": str(index)}, "media", raw[start:start + CHUNK])
        resp = request("POST", f"{API}/media/upload/{media_id}/append",
                       headers={**auth, "Content-Type": ctype}, data=body)
        if resp.status not in (200, 201, 202, 204):
            raise PublishError(f"조각 업로드 실패: {http.error_text(resp)}")
    fin = request("POST", f"{API}/media/upload/{media_id}/finalize", headers=auth)
    if fin.status not in (200, 201, 202):
        raise PublishError(f"미디어 마무리 실패: {http.error_text(fin)}")
    info = (fin.json().get("data") or {}).get("processing_info")
    for _ in range(POLL_TRIES):
        if not info or info.get("state") == "succeeded":
            break
        if info.get("state") == "failed":
            raise PublishError("X 영상 처리 실패")
        sleep(int(info.get("check_after_secs") or 2))
        st = request("GET", f"{API}/media/upload?command=STATUS&media_id={media_id}", headers=auth)
        info = (st.json().get("data") or {}).get("processing_info")
    else:
        raise PublishError("X 영상 처리가 끝나지 않음")
    made = request("POST", f"{API}/tweets", headers=auth, json={
        "text": tweet_text(post.caption), "media": {"media_ids": [str(media_id)]}})
    tweet_id = (made.json().get("data") or {}).get("id")
    if made.status not in (200, 201) or not tweet_id:
        raise PublishError(f"글 작성 실패: {http.error_text(made)}")
    return f"https://x.com/i/web/status/{tweet_id}"
