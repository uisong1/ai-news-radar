"""TikTok Content Posting API Direct Post(FILE_UPLOAD).

감사 전 앱은 SELF_ONLY(나만 보기)만 된다. 공개 범위는 creator_info가 준 값 중에서만 고른다.
"""

from __future__ import annotations

import time

from . import http
from .base import Post, PublishError, check_video

API = "https://open.tiktokapis.com/v2/post/publish"
MIN_CHUNK = 5 * 1024 * 1024
CHUNK = 10 * 1024 * 1024
TITLE_MAX = 2200
PRIVACY = {"private": "SELF_ONLY", "unlisted": "MUTUAL_FOLLOW_FRIENDS", "public": "PUBLIC_TO_EVERYONE"}
POLL_TRIES = 60
POLL_SEC = 5


def chunk_plan(size: int, chunk: int = CHUNK) -> tuple[int, int]:
    """(chunk_size, total_chunk_count). 5MB 미만은 한 번에, 나머지는 마지막 조각에 붙인다."""
    if size < MIN_CHUNK or size <= chunk:
        return size, 1
    return chunk, size // chunk


def ranges(size: int, chunk: int, count: int) -> list[tuple[int, int]]:
    """(처음 바이트, 마지막 바이트) 목록."""
    out = [(i * chunk, (i + 1) * chunk - 1) for i in range(count - 1)]
    out.append(((count - 1) * chunk, size - 1))
    return out


def _post(request, path: str, token: str, body: dict) -> dict:
    resp = request("POST", f"{API}/{path}", headers={"Authorization": f"Bearer {token}"}, json=body)
    data = resp.json()
    err = data.get("error") or {}
    if resp.status != 200 or (err.get("code") not in (None, "", "ok")):
        raise PublishError(f"{path} 실패: {http.error_text(resp)}")
    return data.get("data") or {}


POST_INFO_KEYS = ("disable_comment", "disable_duet", "disable_stitch",
                  "brand_organic_toggle", "brand_content_toggle")


def creator_info(token: str, request=http.request) -> dict:
    """계정 이름·공개 범위 선택지·막힌 상호작용·최대 길이. 게시 화면을 열 때마다 새로 받는다(틱톡 가이드)."""
    return _post(request, "creator_info/query/", token, {})


def post_info(post: Post, level: str) -> dict:
    info = {"title": post.caption[:TITLE_MAX], "privacy_level": level}
    info |= {k: bool(post.options[k]) for k in POST_INFO_KEYS if k in post.options}
    return info


def upload(post: Post, token: str, request=http.request, sleep=time.sleep) -> str:
    size = check_video(post)
    info = creator_info(token, request)
    level = post.options.get("privacy_level") or PRIVACY.get(post.privacy)
    if level not in (info.get("privacy_level_options") or []):
        raise PublishError(f"이 계정에서 고를 수 없는 공개 범위예요({level}). "
                           f"가능: {', '.join(info.get('privacy_level_options') or [])}")
    chunk, count = chunk_plan(size)
    init = _post(request, "video/init/", token, {
        "post_info": post_info(post, level),
        "source_info": {"source": "FILE_UPLOAD", "video_size": size,
                        "chunk_size": chunk, "total_chunk_count": count},
    })
    publish_id, upload_url = init.get("publish_id"), init.get("upload_url")
    if not publish_id or not upload_url:
        raise PublishError("init 응답에 publish_id·upload_url이 없음")
    raw = post.video.read_bytes()
    for first, last in ranges(size, chunk, count):
        resp = request("PUT", upload_url, headers={
            "Content-Type": "video/mp4",
            "Content-Range": f"bytes {first}-{last}/{size}",
        }, data=raw[first:last + 1])
        if resp.status not in (200, 201, 206):
            raise PublishError(f"조각 업로드 실패: {http.error_text(resp)}")
    for _ in range(POLL_TRIES):
        status = _post(request, "status/fetch/", token, {"publish_id": publish_id})
        state = status.get("status")
        if state == "PUBLISH_COMPLETE":
            ids = status.get("publicaly_available_post_id") or []
            return f"https://www.tiktok.com/video/{ids[0]}" if ids else f"틱톡 앱에서 확인 (publish_id {publish_id})"
        if state == "FAILED":
            raise PublishError(f"틱톡 처리 실패: {status.get('fail_reason', '이유 없음')}")
        sleep(POLL_SEC)
    raise PublishError(f"틱톡 처리가 끝나지 않음 (publish_id {publish_id}), 앱에서 확인하세요")
