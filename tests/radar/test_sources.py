from datetime import timezone

from radar.sources import hn, youtube
from tests.radar.helpers import NOW


def test_hn_parse_hit_valid_and_missing_fields():
    item = hn.parse_hit({"objectID": "42", "title": "Claude 5", "created_at_i": 1766300000,
                         "points": "150", "num_comments": 30, "url": "https://a.com"})
    assert item.item_id == "hn-42" and item.likes == 150 and item.url == "https://a.com"
    assert item.published_at.tzinfo == timezone.utc
    assert hn.parse_hit({"objectID": "1", "title": "x"}) is None
    assert hn.parse_hit({"title": "x", "created_at_i": 1}) is None
    assert hn.parse_hit("junk") is None


def test_hn_parse_hit_falls_back_to_discussion_link():
    item = hn.parse_hit({"objectID": "7", "title": "Ask HN: AI?", "created_at_i": 1766300000, "url": None})
    assert item.url == "https://news.ycombinator.com/item?id=7"


def test_fetch_hn_survives_network_error_and_bad_shape():
    def boom(url, params):
        raise OSError("down")
    assert hn.fetch_hn(NOW, fetch=boom) == []
    assert hn.fetch_hn(NOW, fetch=lambda u, p: {"hits": "nope", "nbPages": 1}) == []


def test_youtube_parse_duration():
    assert youtube.parse_duration("PT1M5S") == 65
    assert youtube.parse_duration("PT2H") == 7200
    assert youtube.parse_duration("P1DT1S") == 86401
    assert youtube.parse_duration("garbage") is None
    assert youtube.parse_duration(None) is None


def _video(vid, views, channel="UC1", published="2026-12-20T22:00:00Z"):
    return {"id": vid, "snippet": {"title": f"AI video {vid}", "publishedAt": published,
                                   "channelId": channel, "channelTitle": "Chan"},
            "statistics": {"viewCount": str(views), "likeCount": "10"},
            "contentDetails": {"duration": "PT45S"}}


def test_youtube_parse_video_requires_fields():
    item = youtube.parse_video(_video("v1", 1000), {"UC1": 500.0})
    assert item.item_id == "yt-v1" and item.views == 1000 and item.author_median_views == 500.0
    assert item.duration_s == 45
    broken = _video("v2", 1)
    broken["statistics"] = {}
    assert youtube.parse_video(broken, {}) is None
    assert youtube.parse_video({"id": "v3"}, {}) is None


def test_channel_lookup_params():
    assert youtube.channel_lookup_params("UCabc") == {"id": "UCabc"}
    assert youtube.channel_lookup_params("@chan") == {"forHandle": "@chan"}
    assert youtube.channel_lookup_params("chan") == {"forHandle": "@chan"}


def test_fetch_channel_attaches_median_from_recent_videos():
    responses = {
        "/channels": {"items": [{"contentDetails": {"relatedPlaylists": {"uploads": "UU1"}}}]},
        "/playlistItems": {"items": [{"contentDetails": {"videoId": v}} for v in ("a", "b", "c")]},
        "/videos": {"items": [_video("a", 100), _video("b", 300), _video("c", 9000)]},
    }

    def fake(url, params):
        assert params["key"] == "K"
        return next(v for k, v in responses.items() if url.endswith(k))

    items = youtube.fetch_channel("@chan", "K", fetch=fake)
    assert [i.item_id for i in items] == ["yt-a", "yt-b", "yt-c"]
    assert all(i.author_median_views == 300.0 for i in items)


def test_fetch_youtube_keeps_going_when_a_channel_fails():
    def fake(url, params):
        if url.endswith("/channels"):
            raise OSError("quota")
        if url.endswith("/search"):
            return {"items": [{"id": {"videoId": "s1"}}]}
        return {"items": [_video("s1", 70_000)]}

    items = youtube.fetch_youtube(["@broken"], "K", NOW, fetch=fake)
    assert [i.item_id for i in items] == ["yt-s1"] * len(youtube.settings.YOUTUBE_SEARCH_QUERIES)
