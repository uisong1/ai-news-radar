"""통과 조건·중복 제거·자동 선택. 순수 함수 (pipeline.plan.md 3절, 4절)."""
import re
from datetime import datetime

from radar import settings
from radar.item import Item
from radar.score import Scored, age_hours, outlier_ratio

_AI_RE = re.compile(
    r"\b(" + "|".join(re.escape(k) for k in settings.AI_KEYWORDS) + r")\b", re.I
)


def is_ai_topic(title: str) -> bool:
    return bool(_AI_RE.search(title or ""))


def is_fresh(item: Item, now: datetime) -> bool:
    return settings.MIN_AGE_HOURS <= age_hours(item, now) <= settings.MAX_AGE_HOURS


def meets_minimum(item: Item) -> bool:
    """감시 계정 글은 평소의 WATCH_MIN_RATIO배 이상이면 통과, 나머지는 플랫폼 최소값."""
    if item.from_watchlist:
        ratio = outlier_ratio(item)
        if ratio is not None:
            return ratio >= settings.WATCH_MIN_RATIO
    min_views = settings.MIN_VIEWS.get(item.platform)
    if min_views is not None and (item.views or 0) < min_views:
        return False
    min_points = settings.MIN_POINTS.get(item.platform)
    if min_points is not None and (item.likes or 0) < min_points:
        return False
    return True


def is_english(item: Item) -> bool:
    """플랫폼 언어 코드가 있으면 그것으로, 없으면 제목 글자 중 비ASCII 글자 비율로."""
    if item.language:
        return item.language.split("-")[0] in settings.ALLOWED_LANGUAGES
    letters = [c for c in item.title or "" if c.isalpha()]
    if not letters:
        return True
    non_ascii = sum(1 for c in letters if not c.isascii())
    return non_ascii / len(letters) <= settings.MAX_NON_ASCII_LETTERS


def normalize_url(url: str) -> str:
    return (url or "").strip().rstrip("/").lower()


def passes(item: Item, now: datetime, seen_urls: frozenset[str]) -> bool:
    return (
        is_fresh(item, now)
        and is_ai_topic(item.title)
        and is_english(item)
        and meets_minimum(item)
        and normalize_url(item.url) not in seen_urls
    )


def dedupe(items: list[Item]) -> list[Item]:
    """같은 id나 같은 링크는 처음 것만."""
    seen_ids, seen_urls, out = set(), set(), []
    for it in items:
        url = normalize_url(it.url)
        if it.item_id in seen_ids or url in seen_urls:
            continue
        seen_ids.add(it.item_id)
        seen_urls.add(url)
        out.append(it)
    return out


def filter_items(items: list[Item], now: datetime, seen_urls=frozenset()) -> list[Item]:
    return [it for it in dedupe(items) if passes(it, now, frozenset(seen_urls))]


def pick(scored: list[Scored], recent_topics: frozenset[str]) -> Scored | None:
    """점수 순서대로, 최근 다룬 도구와 겹치지 않는 첫 항목. 다 겹치면 1위."""
    if not scored:
        return None
    for s in scored:
        if not (s.topics & recent_topics):
            return s
    return scored[0]
