"""Hacker News 수집 (Algolia API, 키 필요 없음)."""

from datetime import datetime, timedelta, timezone

from radar import settings
from radar.http import get_json, warn
from radar.item import Item, find_tool_keywords, to_int

ALGOLIA_URL = "https://hn.algolia.com/api/v1/search"


def item_from_hit(hit: object) -> Item | None:
    """Algolia 결과 한 건 → Item. 필수 필드가 없거나 타입이 틀리면 None."""
    if not isinstance(hit, dict):
        return None
    object_id = hit.get("objectID")
    title = hit.get("title")
    created = to_int(hit.get("created_at_i"))
    points = to_int(hit.get("points"))
    if not isinstance(object_id, str) or not object_id:
        return None
    if not isinstance(title, str) or not title.strip() or created is None or points is None:
        return None
    discussion = f"https://news.ycombinator.com/item?id={object_id}"
    url = hit.get("url")
    author = hit.get("author")
    return Item(
        platform="hn",
        item_id=object_id,
        url=url if isinstance(url, str) and url.startswith("http") else discussion,
        author=author if isinstance(author, str) else "",
        title=title.strip(),
        published_at=datetime.fromtimestamp(created, tz=timezone.utc),
        views=None,
        likes=points,
        comments=to_int(hit.get("num_comments")),
        duration_s=None,
        author_median_views=None,
        keywords=find_tool_keywords(title),
        discussion_url=discussion,
    )


def items_from_response(data: object) -> list[Item]:
    hits = data.get("hits") if isinstance(data, dict) else None
    if not isinstance(hits, list):
        warn("HN 응답에 hits 목록이 없음")
        return []
    items = []
    for hit in hits:
        item = item_from_hit(hit)
        if item is None:
            warn("HN 글 하나를 건너뜀 (필드 누락·타입 오류)")
            continue
        items.append(item)
    return items


def fetch_hn(now: datetime) -> list[Item]:
    """최근 MAX_AGE_HOURS 안에 올라온, 최소 점수 이상인 글. 실패하면 빈 목록."""
    since = int((now - timedelta(hours=settings.MAX_AGE_HOURS)).timestamp())
    params = {
        "tags": "story",
        "numericFilters": f"created_at_i>{since},points>={settings.MIN_POINTS_HN}",
        "hitsPerPage": 500,
    }
    try:
        data = get_json(ALGOLIA_URL, params)
    except Exception as error:  # 네트워크 실패는 이 플랫폼만 건너뜀
        warn(f"HN 수집 실패: {type(error).__name__}: {error}")
        return []
    return items_from_response(data)
