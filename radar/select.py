"""통과 조건·중복 제거·상위 N·자동 선택 (순수 함수, 플랜 3·4절)."""

from datetime import datetime

from radar import settings
from radar.item import Item, age_hours, is_ai_topic
from radar.score import Scored

MIN_METRIC = {"youtube": settings.MIN_VIEWS_YOUTUBE, "hn": settings.MIN_POINTS_HN}


def passes(item: Item, now: datetime, covered_urls: frozenset[str] = frozenset()) -> bool:
    """신선도 · AI 주제 · 최소값 · 이미 다룬 소재 아님을 모두 만족하면 True."""
    hours = age_hours(item, now)
    if not settings.MIN_AGE_HOURS <= hours <= settings.MAX_AGE_HOURS:
        return False
    if not is_ai_topic(item.title):
        return False
    metric = item.views if item.platform == "youtube" else item.likes
    minimum = MIN_METRIC.get(item.platform)
    if metric is None or minimum is None or metric < minimum:
        return False
    return item.url not in covered_urls and (item.discussion_url or "") not in covered_urls


def dedupe(items: list[Item]) -> list[Item]:
    """같은 플랫폼·같은 ID는 처음 것만."""
    seen: set[tuple[str, str]] = set()
    unique = []
    for item in items:
        key = (item.platform, item.item_id)
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def top_n(scored: list[Scored], n: int = settings.TOP_N) -> list[Scored]:
    return sorted(scored, key=lambda s: (-s.score, -(s.velocity or 0.0), s.item.item_id))[:n]


def pick(ranked: list[Scored], recent_keywords: frozenset[str]) -> Scored | None:
    """점수 순으로 보면서, 최근 다룬 도구 키워드와 겹치지 않는 첫 항목."""
    for entry in ranked:
        if not set(entry.item.keywords) & recent_keywords:
            return entry
    return None
