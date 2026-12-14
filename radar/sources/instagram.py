"""인스타그램 Graph API Business Discovery (공식, 0원). pipeline.plan.md 결정 3.

필요: 우리 인스타 프로페셔널 계정 id(IG_USER_ID)와 그 계정의 사용자 액세스 토큰(IG_ACCESS_TOKEN).
상대 계정은 비즈니스/크리에이터 계정이어야 하고, 연령 제한 계정은 안 나온다.
"""
import sys
from datetime import datetime

from radar import settings
from radar.item import Item, as_int, make_item_id
from radar.net import get_json
from radar.score import median_or_none

TITLE_MAX = 140
MEDIA_FIELDS = "id,caption,like_count,comments_count,view_count,timestamp,permalink,media_product_type"


def discovery_params(handle: str, token: str) -> dict:
    name = handle.lstrip("@")
    return {
        "fields": f"business_discovery.username({name}){{media.limit({settings.IG_MEDIA_LIMIT}){{{MEDIA_FIELDS}}}}}",
        "access_token": token,
    }


def _time(text) -> datetime | None:
    if not isinstance(text, str):
        return None
    try:  # 인스타는 +0000 꼴
        return datetime.strptime(text, "%Y-%m-%dT%H:%M:%S%z")
    except ValueError:
        return None


def parse_media(raw: dict, handle: str, med_views, med_likes) -> Item | None:
    if not isinstance(raw, dict):
        return None
    mid, link, published = raw.get("id"), raw.get("permalink"), _time(raw.get("timestamp"))
    if not isinstance(mid, str) or not mid or not isinstance(link, str) or published is None:
        return None
    caption = raw.get("caption") if isinstance(raw.get("caption"), str) else ""
    first_line = caption.strip().splitlines()[0] if caption.strip() else "(캡션 없음)"
    return Item(
        platform="Instagram", item_id=make_item_id("Instagram", mid), url=link, author=handle,
        title=first_line[:TITLE_MAX], published_at=published,
        views=as_int(raw.get("view_count")), likes=as_int(raw.get("like_count")),
        comments=as_int(raw.get("comments_count")),
        author_median_views=med_views, author_median_likes=med_likes,
    )


def parse_discovery(data: dict, handle: str) -> list[Item]:
    media = (((data or {}).get("business_discovery") or {}).get("media") or {}).get("data")
    raws = media if isinstance(media, list) else []
    med_views = median_or_none([as_int((r or {}).get("view_count")) for r in raws])
    med_likes = median_or_none([as_int((r or {}).get("like_count")) for r in raws])
    return [i for i in (parse_media(r, handle, med_views, med_likes) for r in raws) if i is not None]


def fetch_instagram(handles: list[str], ig_user_id: str, token: str, fetch=get_json) -> list[Item]:
    url = f"https://graph.facebook.com/{settings.GRAPH_VERSION}/{ig_user_id}"
    items = []
    for handle in handles:
        try:
            items += parse_discovery(fetch(url, discovery_params(handle, token)), handle)
        except Exception as exc:  # 토큰 오류 메시지에 토큰이 섞이지 않게 예외 종류만
            print(f"[경고] 인스타 {handle} 실패: {type(exc).__name__}", file=sys.stderr)
    return items
