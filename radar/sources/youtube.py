"""YouTube 수집 (Data API v3, API 키만 필요).

흐름: 감시 채널(watchlist) + 키워드 검색으로 후보 영상 찾기 → 채널마다 최근 업로드
N개의 조회수 중앙값(평소 조회수) 계산 → 영상 통계와 함께 Item으로.
비용: 키워드 1개당 100유닛(search.list) + 채널당 약 1~2유닛. 하루 한도 10,000유닛.
"""

import statistics
from collections.abc import Callable
from datetime import datetime, timedelta

from radar import settings
from radar.http import get_json, warn
from radar.item import (
    Item, find_tool_keywords, parse_iso_datetime, parse_iso_duration, to_int,
)

API = "https://www.googleapis.com/youtube/v3"
Getter = Callable[[str, dict[str, object]], object]


def _items(data: object) -> list[dict]:
    items = data.get("items") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return []
    return [x for x in items if isinstance(x, dict)]


def _field(data: dict, outer: str, inner: str) -> object:
    nested = data.get(outer)
    return nested.get(inner) if isinstance(nested, dict) else None


def _chunks(values: list[str], size: int = 50) -> list[list[str]]:
    return [values[i:i + size] for i in range(0, len(values), size)]


def uploads_playlist_id(channel: dict) -> str | None:
    details = channel.get("contentDetails")
    playlists = details.get("relatedPlaylists") if isinstance(details, dict) else None
    playlist = playlists.get("uploads") if isinstance(playlists, dict) else None
    return playlist if isinstance(playlist, str) and playlist else None


def median_views(view_counts: list[int | None]) -> int | None:
    values = [v for v in view_counts if isinstance(v, int)]
    if not values:
        return None
    return int(statistics.median(values))


def video_item(video: dict, author_median: int | None) -> Item | None:
    """videos.list 결과 한 건 → Item. 필수 필드 누락·타입 오류면 None."""
    video_id = video.get("id")
    snippet = video.get("snippet")
    stats = video.get("statistics")
    if not isinstance(video_id, str) or not video_id:
        return None
    if not isinstance(snippet, dict) or not isinstance(stats, dict):
        return None
    title = snippet.get("title")
    published = parse_iso_datetime(snippet.get("publishedAt"))
    views = to_int(stats.get("viewCount"))
    if not isinstance(title, str) or not title.strip() or published is None or views is None:
        return None
    channel_title = snippet.get("channelTitle")
    details = video.get("contentDetails")
    return Item(
        platform="youtube",
        item_id=video_id,
        url=f"https://www.youtube.com/watch?v={video_id}",
        author=channel_title if isinstance(channel_title, str) else "",
        title=title.strip(),
        published_at=published,
        views=views,
        likes=to_int(stats.get("likeCount")),
        comments=to_int(stats.get("commentCount")),
        duration_s=parse_iso_duration(details.get("duration")) if isinstance(details, dict) else None,
        author_median_views=author_median,
        keywords=find_tool_keywords(title),
    )


def _view_count(video: object) -> int | None:
    stats = video.get("statistics") if isinstance(video, dict) else None
    return to_int(stats.get("viewCount")) if isinstance(stats, dict) else None


def _channel_id_of(video: dict) -> str | None:
    snippet = video.get("snippet")
    channel_id = snippet.get("channelId") if isinstance(snippet, dict) else None
    return channel_id if isinstance(channel_id, str) and channel_id else None


def _resolve_watchlist(handles: list[str], key: str, get: Getter) -> list[dict]:
    """감시 목록(@핸들 또는 UC… 채널 ID) → channels.list 결과."""
    channels = []
    ids = [h for h in handles if h.startswith("UC")]
    for chunk in _chunks(ids):
        channels += _items(get(f"{API}/channels", {"part": "contentDetails", "id": ",".join(chunk), "key": key}))
    for handle in (h for h in handles if not h.startswith("UC")):
        found = _items(get(f"{API}/channels", {"part": "contentDetails", "forHandle": handle, "key": key}))
        if not found:
            warn(f"YouTube 감시 채널을 못 찾음: {handle}")
        channels += found
    return channels


def _search_video_ids(now: datetime, key: str, get: Getter) -> list[str]:
    after = (now - timedelta(hours=settings.YOUTUBE_SEARCH_HOURS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ids: list[str] = []
    for keyword in settings.YOUTUBE_SEARCH_KEYWORDS:
        try:
            data = get(f"{API}/search", {
                "part": "id", "type": "video", "q": keyword, "order": "viewCount",
                "publishedAfter": after, "maxResults": settings.YOUTUBE_SEARCH_MAX_RESULTS,
                "key": key,
            })
        except Exception as error:
            warn(f"YouTube 키워드 검색 실패({keyword}): {type(error).__name__}: {error}")
            continue
        for result in _items(data):
            video_id = _field(result, "id", "videoId")
            if isinstance(video_id, str) and video_id not in ids:
                ids.append(video_id)
    return ids


def _videos(ids: list[str], key: str, get: Getter) -> dict[str, dict]:
    found: dict[str, dict] = {}
    for chunk in _chunks(ids):
        data = get(f"{API}/videos", {
            "part": "snippet,statistics,contentDetails", "id": ",".join(chunk), "key": key,
        })
        for video in _items(data):
            if isinstance(video.get("id"), str):
                found[video["id"]] = video
    return found


def _recent_upload_ids(playlist_id: str, key: str, get: Getter) -> list[str]:
    data = get(f"{API}/playlistItems", {
        "part": "contentDetails", "playlistId": playlist_id,
        "maxResults": settings.CHANNEL_RECENT_VIDEOS, "key": key,
    })
    ids = []
    for entry in _items(data):
        video_id = _field(entry, "contentDetails", "videoId")
        if isinstance(video_id, str):
            ids.append(video_id)
    return ids


def fetch_youtube(now: datetime, key: str, watch_handles: list[str], get: Getter = get_json) -> list[Item]:
    """감시 채널의 최근 영상 + 키워드 검색 영상. 실패하면 경고 후 빈 목록."""
    try:
        return _fetch(now, key, watch_handles, get)
    except Exception as error:  # 네트워크·할당량 실패는 이 플랫폼만 건너뜀
        warn(f"YouTube 수집 실패: {type(error).__name__}: {error}")
        return []


def _fetch(now: datetime, key: str, watch_handles: list[str], get: Getter) -> list[Item]:
    watch_channels = _resolve_watchlist(watch_handles, key, get)
    search_ids = _search_video_ids(now, key, get)
    search_videos = _videos(search_ids, key, get)

    # 후보를 낸 채널 모두: 감시 채널 + 검색에서 나온 채널
    channel_ids = {c["id"] for c in watch_channels if isinstance(c.get("id"), str)}
    watch_ids = set(channel_ids)
    channel_ids |= {cid for v in search_videos.values() if (cid := _channel_id_of(v))}
    known = {c["id"]: c for c in watch_channels if isinstance(c.get("id"), str)}
    missing = sorted(channel_ids - known.keys())
    for chunk in _chunks(missing):
        for channel in _items(get(f"{API}/channels", {"part": "contentDetails", "id": ",".join(chunk), "key": key})):
            if isinstance(channel.get("id"), str):
                known[channel["id"]] = channel

    # 채널별 최근 업로드 → 평소 조회수(중앙값)
    uploads: dict[str, list[str]] = {}
    for channel_id, channel in known.items():
        playlist = uploads_playlist_id(channel)
        if playlist is None:
            warn(f"YouTube 채널 업로드 목록 없음: {channel_id}")
            continue
        try:
            uploads[channel_id] = _recent_upload_ids(playlist, key, get)
        except Exception as error:
            warn(f"YouTube 채널 최근 영상 실패({channel_id}): {type(error).__name__}")
    all_ids = sorted({vid for ids in uploads.values() for vid in ids} - search_videos.keys())
    videos = {**search_videos, **_videos(all_ids, key, get)}

    medians = {
        channel_id: median_views([_view_count(videos.get(vid)) for vid in ids])
        for channel_id, ids in uploads.items()
    }

    # 후보 = 검색 영상 + 감시 채널의 최근 영상 (신선도는 선별 단계에서 거른다)
    candidate_ids = list(search_videos)
    for channel_id in watch_ids:
        candidate_ids += [v for v in uploads.get(channel_id, []) if v not in candidate_ids]

    items = []
    for video_id in candidate_ids:
        video = videos.get(video_id)
        if video is None:
            continue
        item = video_item(video, medians.get(_channel_id_of(video) or ""))
        if item is None:
            warn(f"YouTube 영상 하나를 건너뜀 (필드 누락·타입 오류): {video_id}")
            continue
        items.append(item)
    return items
