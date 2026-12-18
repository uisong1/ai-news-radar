"""플랫폼 함수가 같이 쓰는 모양."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

PLATFORMS = ("YouTube", "인스타", "틱톡", "X")


@dataclass(frozen=True)
class Post:
    video: Path
    title: str          # YouTube 제목(100자 안)
    caption: str        # 플랫폼별 캡션(앱의 captions.md)
    privacy: str        # private | unlisted | public (앱에서 사람이 고름)
    options: dict = field(default_factory=dict)  # 플랫폼별 추가 설정(틱톡: privacy_level, disable_* 등)


@dataclass(frozen=True)
class PublishResult:
    platform: str
    ok: bool
    url: str = ""
    error: str = ""


class PublishError(Exception):
    """사람에게 보여 줄 실패 이유."""


def check_video(post: Post) -> int:
    if not post.video.is_file():
        raise PublishError(f"영상 파일이 없음: {post.video}")
    size = post.video.stat().st_size
    if size == 0:
        raise PublishError("영상 파일이 비어 있음")
    return size
