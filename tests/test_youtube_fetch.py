"""fetch_youtube 흐름을 가짜 API로 확인 (네트워크 없음)."""

from conftest import NOW
from radar.sources.youtube import fetch_youtube


def _video(video_id, channel, views, published="2026-12-13T00:00:00Z", title="Claude trick"):
    return {"id": video_id, "snippet": {"publishedAt": published, "channelId": channel,
                                        "title": title, "channelTitle": channel},
            "statistics": {"viewCount": str(views)}, "contentDetails": {"duration": "PT50S"}}


VIDEOS = {
    "hit": _video("hit", "UCsearch", 300_000),
    "old1": _video("old1", "UCsearch", 10_000, "2026-11-01T00:00:00Z"),
    "old2": _video("old2", "UCsearch", 30_000, "2026-11-02T00:00:00Z"),
    "w_new": _video("w_new", "UCwatch", 80_000),
    "w_old": _video("w_old", "UCwatch", 40_000, "2026-11-01T00:00:00Z"),
}
UPLOADS = {"UUsearch": ["hit", "old1", "old2"], "UUwatch": ["w_new", "w_old"]}


def fake_get(url, params):
    assert params["key"] == "k"
    endpoint = url.rsplit("/", 1)[1]
    if endpoint == "search":
        return {"items": [{"id": {"videoId": "hit"}}]}
    if endpoint == "videos":
        return {"items": [VIDEOS[v] for v in params["id"].split(",") if v in VIDEOS]}
    if endpoint == "channels":
        ids = [params["forHandle"]] if "forHandle" in params else params["id"].split(",")
        mapping = {"@watch": "UCwatch", "UCsearch": "UCsearch"}
        return {"items": [{"id": mapping[i], "contentDetails": {"relatedPlaylists": {"uploads": "UU" + mapping[i][2:]}}}
                          for i in ids if i in mapping]}
    if endpoint == "playlistItems":
        return {"items": [{"contentDetails": {"videoId": v}} for v in UPLOADS[params["playlistId"]]]}
    raise AssertionError(endpoint)


def test_fetch_youtube_flow():
    items = {i.item_id: i for i in fetch_youtube(NOW, "k", ["@watch"], get=fake_get)}
    # 검색 영상 + 감시 채널의 최근 업로드 전부 (신선도는 선별에서 거름)
    assert set(items) == {"hit", "w_new", "w_old"}
    assert items["hit"].author_median_views == 30_000   # 중앙값(300k, 10k, 30k)
    assert items["w_new"].author_median_views == 60_000  # 중앙값(80k, 40k)


def test_fetch_youtube_failure_returns_empty(capsys):
    def broken(url, params):
        raise OSError("down")
    assert fetch_youtube(NOW, "secret-key", [], get=broken) == []
    assert "secret-key" not in capsys.readouterr().err
