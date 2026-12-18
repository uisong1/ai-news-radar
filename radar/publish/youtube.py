"""YouTube Data API v3 재개형 업로드(videos.insert). 세로 3분 이하면 쇼츠로 분류된다."""

from __future__ import annotations


from . import http
from .base import Post, PublishError, check_video

UPLOAD_URL = ("https://www.googleapis.com/upload/youtube/v3/videos"
              "?uploadType=resumable&part=snippet,status")
CATEGORY_SCIENCE_TECH = "28"
TITLE_MAX = 100
DESCRIPTION_MAX = 5000
PRIVACY = {"private": "private", "unlisted": "unlisted", "public": "public"}


def metadata(post: Post) -> dict:
    title = (post.title.strip() or post.caption.strip().splitlines()[0])[:TITLE_MAX]
    return {
        "snippet": {"title": title, "description": post.caption[:DESCRIPTION_MAX],
                    "categoryId": CATEGORY_SCIENCE_TECH},
        "status": {"privacyStatus": PRIVACY[post.privacy], "selfDeclaredMadeForKids": False},
    }


def upload(post: Post, token: str, request=http.request, sleep=None) -> str:
    size = check_video(post)
    if post.privacy not in PRIVACY:
        raise PublishError(f"모르는 공개 범위: {post.privacy}")
    start = request("POST", UPLOAD_URL, headers={
        "Authorization": f"Bearer {token}",
        "X-Upload-Content-Type": "video/mp4",
        "X-Upload-Content-Length": str(size),
    }, json=metadata(post))
    location = start.headers.get("location")
    if start.status != 200 or not location:
        raise PublishError(f"업로드 시작 실패: {http.error_text(start)}")
    done = request("PUT", location, headers={"Content-Type": "video/mp4"},
                   data=post.video.read_bytes())
    video_id = done.json().get("id")
    if done.status not in (200, 201) or not video_id:
        raise PublishError(f"업로드 실패: {http.error_text(done)}")
    return f"https://youtube.com/shorts/{video_id}"


