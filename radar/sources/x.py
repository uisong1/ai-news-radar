"""X API v2 (Bearer 토큰, 사용량 과금). pipeline.plan.md 2절, 결정 2: 계정 10개.

비용 아끼기:
- 사용자 id는 한 번만 찾아 캐시(sources/x_cache.json)에 둔다 (사용자 조회 $0.010).
- 매일 게시 후 6~30시간 된 글만 읽는다. 하루 한 번 돌면 같은 글을 두 번 사지 않는다.
- 평소 기준(좋아요·노출 중앙값)은 지난번에 읽은 글 기록으로 계산한다 (추가 읽기 없음).
"""
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

from radar import settings
from radar.item import Item, as_int, make_item_id
from radar.score import median_or_none

API = "https://api.x.com/2"
TITLE_MAX = 140


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_tweet(raw: dict, handle: str, entry: dict) -> Item | None:
    if not isinstance(raw, dict):
        return None
    tid, text = raw.get("id"), raw.get("text")
    metrics = raw.get("public_metrics") if isinstance(raw.get("public_metrics"), dict) else {}
    created = raw.get("created_at")
    try:
        published = datetime.fromisoformat(created.replace("Z", "+00:00")) if isinstance(created, str) else None
    except ValueError:
        published = None
    likes = as_int(metrics.get("like_count"))
    if not isinstance(tid, str) or not tid or not isinstance(text, str) or published is None or likes is None:
        return None
    name = handle.lstrip("@")
    return Item(
        platform="X", item_id=make_item_id("X", tid), url=f"https://x.com/{name}/status/{tid}",
        author=handle, title=" ".join(text.split())[:TITLE_MAX], published_at=published,
        views=as_int(metrics.get("impression_count")), likes=likes,
        comments=as_int(metrics.get("reply_count")),
        author_median_views=median_or_none(entry.get("impressions", [])),
        author_median_likes=median_or_none(entry.get("likes", [])),
    )


def updated_entry(entry: dict, items: list[Item]) -> dict:
    """새로 읽은 글의 수치를 기록에 더한 새 dict (원본은 그대로)."""
    keep = settings.X_HISTORY
    likes = (list(entry.get("likes", [])) + [i.likes for i in items if i.likes is not None])[-keep:]
    imps = (list(entry.get("impressions", [])) + [i.views for i in items if i.views is not None])[-keep:]
    return {**entry, "likes": likes, "impressions": imps}


def load_cache(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        print(f"[경고] X 캐시를 읽지 못해 새로 시작: {path}", file=sys.stderr)
        return {}
    return data if isinstance(data, dict) else {}


def save_cache(path: Path, cache: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cache, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def _user_id(handle: str, entry: dict, token: str, fetch) -> str | None:
    if entry.get("user_id"):
        return entry["user_id"]
    data = fetch(f"{API}/users/by/username/{handle.lstrip('@')}", {}, token)
    uid = (data.get("data") or {}).get("id") if isinstance(data.get("data"), dict) else None
    return uid if isinstance(uid, str) and uid else None


def fetch_account(handle: str, entry: dict, token: str, now: datetime, fetch) -> tuple[list[Item], dict]:
    uid = _user_id(handle, entry, token, fetch)
    if not uid:
        print(f"[경고] X 계정을 못 찾음: {handle}", file=sys.stderr)
        return [], entry
    lo, hi = settings.X_WINDOW_HOURS
    data = fetch(f"{API}/users/{uid}/tweets", {
        "start_time": iso(now - timedelta(hours=hi)), "end_time": iso(now - timedelta(hours=lo)),
        "max_results": settings.X_MAX_RESULTS, "exclude": "retweets,replies",
        "tweet.fields": "created_at,public_metrics",
    }, token)
    raws = data.get("data") if isinstance(data.get("data"), list) else []
    base = {**entry, "user_id": uid}
    items = [i for i in (parse_tweet(r, handle, base) for r in raws) if i is not None]
    return items, updated_entry(base, items)


def get_with_bearer(url: str, params: dict, token: str) -> dict:
    import urllib.parse
    import urllib.request
    full = f"{url}?{urllib.parse.urlencode(params)}" if params else url
    req = urllib.request.Request(full, headers={"Authorization": f"Bearer {token}",
                                                "User-Agent": settings.USER_AGENT})
    with urllib.request.urlopen(req, timeout=settings.HTTP_TIMEOUT) as resp:
        data = json.load(resp)
    if not isinstance(data, dict):
        raise ValueError("JSON 응답이 객체가 아님")
    return data


def fetch_x(handles: list[str], token: str, now: datetime, cache: dict,
            fetch=get_with_bearer) -> tuple[list[Item], dict]:
    items, new_cache = [], dict(cache)
    for handle in handles:
        try:
            got, entry = fetch_account(handle, cache.get(handle, {}), token, now, fetch)
        except Exception as exc:
            print(f"[경고] X {handle} 실패: {exc}", file=sys.stderr)
            continue
        items += got
        new_cache[handle] = entry
    return items, new_cache
