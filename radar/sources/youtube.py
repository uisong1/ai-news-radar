"""YouTube Data API v3 (API 키). 감시 채널 + 키워드 검색 (pipeline.plan.md 2절).

유닛: channels/playlistItems/videos.list 1, search.list는 별도 하루 100회.
"""
import re
import sys
from dataclasses import replace
from datetime import datetime, timedelta

from radar import settings
from radar.item import Item, as_int, make_item_id
from radar.net import get_json
from radar.score import median_or_none

API = "https://www.googleapis.com/youtube/v3"
_DURATION_RE = re.compile(r"^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$")
MAX_IDS_PER_CALL = 50


def parse_duration(text) -> int | None:
    """ISO 8601 길이 'PT1M5S' → 65초."""
    m = _DURATION_RE.match(text or "") if isinstance(text, str) else None
    if not m or not any(m.groups()):
        return None
    d, h, mi, s = (int(g) if g else 0 for g in m.groups())
    return ((d * 24 + h) * 60 + mi) * 60 + s


def parse_time(text) -> datetime | None:
    if not isinstance(text, str):
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


def parse_video(raw: dict, median_by_channel: dict[str, float]) -> Item | None:
    """videos.list 응답 한 개 → Item. 필수 필드가 없으면 None."""
    if not isinstance(raw, dict):
        return None
    vid = raw.get("id")
    snippet = raw.get("snippet") if isinstance(raw.get("snippet"), dict) else {}
    stats = raw.get("statistics") if isinstance(raw.get("statistics"), dict) else {}
    details = raw.get("contentDetails") if isinstance(raw.get("contentDetails"), dict) else {}
    title = snippet.get("title")
    published = parse_time(snippet.get("publishedAt"))
    views = as_int(stats.get("viewCount"))
    if not isinstance(vid, str) or not vid or not isinstance(title, str) or published is None or views is None:
        return None
    channel_id = str(snippet.get("channelId") or "")
    lang = snippet.get("defaultAudioLanguage") or snippet.get("defaultLanguage")
    return Item(
        platform="YouTube",
        item_id=make_item_id("YouTube", vid),
        url=f"https://www.youtube.com/watch?v={vid}",
        author=str(snippet.get("channelTitle") or channel_id),
        title=title,
        published_at=published,
        views=views,
        likes=as_int(stats.get("likeCount")),
        comments=as_int(stats.get("commentCount")),
        duration_s=parse_duration(details.get("duration")),
        author_median_views=median_by_channel.get(channel_id),
        language=lang.lower() if isinstance(lang, str) and lang else None,
    )


def _items_of(data: dict) -> list:
    items = data.get("items")
    return items if isinstance(items, list) else []


def _videos(ids: list[str], key: str, fetch) -> list[dict]:
    out = []
    for i in range(0, len(ids), MAX_IDS_PER_CALL):
        chunk = ids[i:i + MAX_IDS_PER_CALL]
        data = fetch(f"{API}/videos", {
            "part": "snippet,statistics,contentDetails", "id": ",".join(chunk), "key": key,
        })
        out.extend(_items_of(data))
    return out


def channel_lookup_params(handle: str) -> dict:
    """'@name'은 forHandle, 'UC…'는 id로 찾는다."""
    handle = handle.strip()
    if handle.startswith("UC"):
        return {"id": handle}
    return {"forHandle": handle if handle.startswith("@") else f"@{handle}"}


def _uploads_playlist(handle: str, key: str, fetch) -> str | None:
    data = fetch(f"{API}/channels", {"part": "contentDetails", "key": key, **channel_lookup_params(handle)})
    for ch in _items_of(data):
        uploads = (((ch or {}).get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads")
        if isinstance(uploads, str) and uploads:
            return uploads
    return None


def _recent_video_ids(playlist: str, key: str, fetch) -> list[str]:
    data = fetch(f"{API}/playlistItems", {
        "part": "contentDetails", "playlistId": playlist,
        "maxResults": settings.MEDIAN_SAMPLE, "key": key,
    })
    ids = [((it or {}).get("contentDetails") or {}).get("videoId") for it in _items_of(data)]
    return [i for i in ids if isinstance(i, str) and i]


def _median_views(raws: list[dict]) -> float | None:
    return median_or_none([as_int(((r or {}).get("statistics") or {}).get("viewCount")) for r in raws])


def _channel_id(raw: dict) -> str:
    return str(((raw or {}).get("snippet") or {}).get("channelId") or "")


def fetch_channel(handle: str, key: str, fetch=get_json) -> list[Item]:
    """채널 최근 영상 N개를 가져와 채널 중앙값을 붙인다 (신선도 거르기는 select에서)."""
    playlist = _uploads_playlist(handle, key, fetch)
    if not playlist:
        print(f"[경고] YouTube 채널을 못 찾음: {handle}", file=sys.stderr)
        return []
    raws = _videos(_recent_video_ids(playlist, key, fetch), key, fetch)
    med = _median_views(raws)
    median_by_channel = {cid: med for cid in {_channel_id(r) for r in raws} if cid and med}
    items = [i for i in (parse_video(r, median_by_channel) for r in raws) if i is not None]
    return [replace(i, from_watchlist=True) for i in items]


def uploads_playlist_of(channel_id: str) -> str | None:
    """채널 id 'UCxxxx'의 업로드 재생목록은 'UUxxxx' (channels.list 호출 없이)."""
    return "UU" + channel_id[2:] if channel_id.startswith("UC") and len(channel_id) > 2 else None


def channel_medians(channel_ids, key: str, fetch=get_json, cache: dict | None = None) -> dict[str, float]:
    """채널마다 최근 영상 조회 중앙값. 채널당 약 2유닛. 실패한 채널은 빠진다."""
    cache = {} if cache is None else cache
    for cid in channel_ids:
        if cid in cache:
            continue
        playlist = uploads_playlist_of(cid)
        cache[cid] = None
        if not playlist:
            continue
        try:
            cache[cid] = _median_views(_videos(_recent_video_ids(playlist, key, fetch), key, fetch))
        except Exception as exc:
            print(f"[경고] 채널 중앙값 실패 {cid}: {type(exc).__name__}", file=sys.stderr)
    return {cid: med for cid, med in cache.items() if med}


def search_recent(query: str, key: str, now: datetime, fetch=get_json, median_cache: dict | None = None) -> list[Item]:
    """키워드 발견: 최근 72시간 조회수순. 찾은 영상 채널의 중앙값도 구해 배수를 낸다."""
    after = (now - timedelta(hours=settings.MAX_AGE_HOURS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    data = fetch(f"{API}/search", {
        "part": "id", "type": "video", "q": query, "order": "viewCount",
        "publishedAfter": after, "maxResults": settings.YOUTUBE_SEARCH_PER_QUERY, "key": key,
        "relevanceLanguage": "en", "regionCode": "US",  # 해외 레퍼런스만
    })
    ids = [((r or {}).get("id") or {}).get("videoId") for r in _items_of(data)]
    ids = [i for i in ids if isinstance(i, str) and i]
    raws = _videos(ids, key, fetch)
    medians = channel_medians({_channel_id(r) for r in raws if _channel_id(r)}, key, fetch, median_cache)
    return [i for i in (parse_video(r, medians) for r in raws) if i is not None]


def fetch_youtube(handles: list[str], key: str, now: datetime, fetch=get_json) -> list[Item]:
    items: list[Item] = []
    for handle in handles:
        try:
            items.extend(fetch_channel(handle, key, fetch))
        except Exception as exc:  # 채널 하나 실패해도 계속
            print(f"[경고] YouTube {handle} 실패: {exc}", file=sys.stderr)
    median_cache: dict = {}
    for query in settings.YOUTUBE_SEARCH_QUERIES:
        try:
            items.extend(search_recent(query, key, now, fetch, median_cache))
        except Exception as exc:
            print(f"[경고] YouTube 검색 '{query}' 실패: {exc}", file=sys.stderr)
    return items


COMMENT_MAX_CHARS = 200


def video_id_from_url(url: str) -> str | None:
    m = re.search(r"(?:v=|youtu\.be/|/shorts/)([A-Za-z0-9_-]{6,})", url or "")
    return m.group(1) if m else None


def parse_comments(data: dict) -> list[str]:
    """commentThreads 응답 → 댓글 글만 (작성자 정보는 버림)."""
    out = []
    for thread in _items_of(data):
        top = (((thread or {}).get("snippet") or {}).get("topLevelComment") or {}).get("snippet") or {}
        text = top.get("textDisplay")
        if isinstance(text, str) and text.strip():
            out.append(" ".join(text.split())[:COMMENT_MAX_CHARS])
    return out


def fetch_top_comments(url: str, key: str, limit: int, fetch=get_json) -> list[str]:
    vid = video_id_from_url(url)
    if not vid:
        return []
    try:
        data = fetch(f"{API}/commentThreads", {
            "part": "snippet", "videoId": vid, "order": "relevance",
            "maxResults": limit, "textFormat": "plainText", "key": key,
        })
    except Exception as exc:  # 댓글이 꺼진 영상 등
        print(f"[경고] 댓글 가져오기 실패: {exc}", file=sys.stderr)
        return []
    return parse_comments(data)
