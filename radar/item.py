"""플랫폼 공통 글 하나. 외부 응답은 여기 오기 전에 검사한다."""
import re
from dataclasses import dataclass
from datetime import datetime

PLATFORM_PREFIX = {"YouTube": "yt", "HN": "hn", "X": "x", "Instagram": "ig"}
_ID_SAFE = re.compile(r"[^A-Za-z0-9_-]")
MAX_ID_LEN = 64


@dataclass(frozen=True)
class Item:
    platform: str
    item_id: str
    url: str
    author: str
    title: str
    published_at: datetime          # 시간대 포함
    views: int | None = None        # 조회·재생 수 (HN은 None)
    likes: int | None = None        # 좋아요·HN 점수
    comments: int | None = None
    duration_s: int | None = None
    author_median_views: float | None = None
    author_median_likes: float | None = None   # 조회수가 없는 글(인스타 사진 등)의 평소 기준
    from_watchlist: bool = False    # 감시 계정에서 온 글 (최소값 대신 배수로 통과)
    language: str | None = None     # 플랫폼이 알려 준 언어 코드 (예: "en", "vi")


def make_item_id(platform: str, raw_id: str) -> str:
    """대시보드 약속: <플랫폼 약자>-<원래 id>, 영숫자·_·-만, 64자 이하."""
    prefix = PLATFORM_PREFIX.get(platform)
    if prefix is None:
        raise ValueError(f"모르는 플랫폼: {platform}")
    cleaned = _ID_SAFE.sub("", str(raw_id))
    if not cleaned:
        raise ValueError(f"id가 비었음: {raw_id!r}")
    return f"{prefix}-{cleaned}"[:MAX_ID_LEN]


def as_int(value) -> int | None:
    """API가 숫자를 문자열로 주거나 빼먹는 경우를 견딘다."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
