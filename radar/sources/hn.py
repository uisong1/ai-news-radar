"""Hacker News (Algolia API, 키 불필요)."""
import sys
import time
from datetime import datetime, timezone

from radar import settings
from radar.item import Item, as_int, make_item_id
from radar.net import get_json

SEARCH_URL = "https://hn.algolia.com/api/v1/search_by_date"


def parse_hit(hit: dict) -> Item | None:
    """필드가 빠졌거나 타입이 틀리면 None."""
    if not isinstance(hit, dict):
        return None
    object_id = hit.get("objectID")
    title = hit.get("title")
    created = as_int(hit.get("created_at_i"))
    if not object_id or not isinstance(title, str) or not title or created is None:
        return None
    discussion = f"https://news.ycombinator.com/item?id={object_id}"
    url = hit.get("url") if isinstance(hit.get("url"), str) and hit.get("url") else discussion
    return Item(
        platform="HN",
        item_id=make_item_id("HN", object_id),
        url=url,
        author=str(hit.get("author") or ""),
        title=title,
        published_at=datetime.fromtimestamp(created, timezone.utc),
        likes=as_int(hit.get("points")) or 0,
        comments=as_int(hit.get("num_comments")) or 0,
    )


def fetch_hn(now: datetime, fetch=get_json) -> list[Item]:
    since = int(now.timestamp() - settings.MAX_AGE_HOURS * 3600)
    min_points = settings.MIN_POINTS["HN"]
    items: list[Item] = []
    for page in range(settings.HN_PAGES):
        params = {
            "tags": "story",
            "numericFilters": f"created_at_i>{since},points>={min_points}",
            "hitsPerPage": 100,
            "page": page,
        }
        try:
            data = fetch(SEARCH_URL, params)
        except Exception as exc:  # 네트워크 실패는 HN만 건너뜀
            print(f"[경고] HN 수집 실패: {exc}", file=sys.stderr)
            break
        hits = data.get("hits") if isinstance(data.get("hits"), list) else []
        items.extend(i for i in (parse_hit(h) for h in hits) if i is not None)
        if page + 1 >= (as_int(data.get("nbPages")) or 0):
            break
        time.sleep(0.5)
    return items
