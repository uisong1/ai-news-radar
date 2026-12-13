"""글 하나를 나타내는 불변 Item과 키워드·시간 도우미 (순수 함수)."""

import re
from dataclasses import dataclass
from datetime import datetime, timezone

from radar import settings


@dataclass(frozen=True)
class Item:
    platform: str                 # "youtube" | "hn"
    item_id: str
    url: str
    author: str
    title: str
    published_at: datetime        # UTC, tz-aware
    views: int | None             # HN은 None
    likes: int | None             # HN은 점수(points)
    comments: int | None
    duration_s: int | None        # 영상 길이, 영상이 아니면 None
    author_median_views: int | None  # 채널 최근 업로드 조회수 중앙값
    keywords: tuple[str, ...] = ()   # 제목에서 찾은 도구 키워드
    discussion_url: str | None = None  # HN 토론 페이지


def _pattern(keyword: str) -> re.Pattern:
    if keyword.isascii():
        return re.compile(r"(?<![a-z0-9])" + re.escape(keyword) + r"(?![a-z0-9])")
    return re.compile(re.escape(keyword))


_AI_PATTERNS = tuple(_pattern(k) for k in settings.AI_KEYWORDS)
_TOOL_PATTERNS = tuple((k, _pattern(k)) for k in settings.TOOL_KEYWORDS)


def find_tool_keywords(text: str) -> tuple[str, ...]:
    """제목에 나온 도구·회사 키워드 (설정 순서대로, 중복 없이)."""
    lowered = text.lower()
    return tuple(k for k, p in _TOOL_PATTERNS if p.search(lowered))


def is_ai_topic(text: str) -> bool:
    lowered = text.lower()
    if any(p.search(lowered) for p in _AI_PATTERNS):
        return True
    return bool(find_tool_keywords(text))


def parse_iso_datetime(value: object) -> datetime | None:
    """'2026-12-13T05:00:00Z' 같은 문자열 → UTC datetime. 틀리면 None."""
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


_DURATION = re.compile(r"^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$")


def parse_iso_duration(value: object) -> int | None:
    """YouTube 길이 'PT1M5S' → 65초. 틀리면 None."""
    if not isinstance(value, str):
        return None
    match = _DURATION.match(value)
    if not match or value in ("P", "PT"):
        return None
    days, hours, minutes, seconds = (int(g) if g else 0 for g in match.groups())
    return ((days * 24 + hours) * 60 + minutes) * 60 + seconds


def to_int(value: object) -> int | None:
    """API 숫자 필드(문자열일 수도 있음) → int. 틀리면 None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None


def age_hours(item: Item, now: datetime) -> float:
    return (now - item.published_at).total_seconds() / 3600
