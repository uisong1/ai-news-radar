from datetime import timedelta

from radar.score import outlier_ratio
from radar.select import meets_minimum
from radar.sources import instagram, x
from tests.radar.helpers import NOW, make


def _tweet(tid, likes, imps=None, hours=10):
    created = (NOW - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    m = {"like_count": likes, "reply_count": 3}
    if imps is not None:
        m["impression_count"] = imps
    return {"id": tid, "text": "New  Claude\nfeature", "created_at": created, "public_metrics": m}


def test_parse_tweet_and_missing_fields():
    it = x.parse_tweet(_tweet("1", 900, 50_000), "@acme", {"likes": [100, 300], "impressions": [10_000]})
    assert it.item_id == "x-1" and it.url == "https://x.com/acme/status/1"
    assert it.title == "New Claude feature" and it.views == 50_000
    assert it.author_median_likes == 200 and it.author_median_views == 10_000
    assert x.parse_tweet({"id": "2", "text": "a"}, "@acme", {}) is None
    assert x.parse_tweet({**_tweet("3", 1), "created_at": "bad"}, "@acme", {}) is None


def test_updated_entry_is_new_dict_and_keeps_last_n():
    entry = {"user_id": "9", "likes": list(range(25))}
    new = x.updated_entry(entry, [x.parse_tweet(_tweet("1", 999), "@a", {})])
    assert entry["likes"] == list(range(25))  # 원본 그대로
    assert new["likes"][-1] == 999 and len(new["likes"]) == 20 and new["user_id"] == "9"


def test_fetch_x_reads_window_caches_user_id_and_skips_failures():
    calls = []

    def fake(url, params, token):
        calls.append((url, params))
        assert token == "T"
        if url.endswith("/users/by/username/acme"):
            return {"data": {"id": "42"}}
        if url.endswith("/users/by/username/broken"):
            raise OSError("401")
        return {"data": [_tweet("1", 800)]}

    items, cache = x.fetch_x(["@acme", "@broken"], "T", NOW, {}, fetch=fake)
    assert [i.item_id for i in items] == ["x-1"]
    assert cache["@acme"]["user_id"] == "42" and cache["@acme"]["likes"] == [800]
    assert "@broken" not in cache
    timeline = calls[1][1]
    assert timeline["start_time"] == "2026-12-20T16:00:00Z" and timeline["end_time"] == "2026-12-21T16:00:00Z"

    calls.clear()
    x.fetch_x(["@acme"], "T", NOW, cache, fetch=fake)
    assert not any("by/username" in u for u, _ in calls)  # 두 번째부터 사용자 조회 안 함


def test_x_cache_roundtrip_and_bad_file(tmp_path):
    p = tmp_path / "c.json"
    assert x.load_cache(p) == {}
    x.save_cache(p, {"@a": {"likes": [1]}})
    assert x.load_cache(p) == {"@a": {"likes": [1]}}
    p.write_text("{broken", encoding="utf-8")
    assert x.load_cache(p) == {}


def _media(mid, views, likes, ts="2026-12-21T02:00:00+0000"):
    return {"id": mid, "caption": "AI tool demo\n#ai", "like_count": likes, "comments_count": 4,
            "view_count": views, "timestamp": ts, "permalink": f"https://instagram.com/reel/{mid}"}


def test_instagram_discovery_params_and_parse():
    params = instagram.discovery_params("@acme", "TOKEN")
    assert params["fields"].startswith("business_discovery.username(acme){media.limit(15){id,caption")
    data = {"business_discovery": {"media": {"data": [
        _media("1", 300_000, 9000), _media("2", 100_000, 1000), _media("3", None, 500), {"id": "bad"}]}}}
    items = instagram.parse_discovery(data, "@acme")
    assert [i.item_id for i in items] == ["ig-1", "ig-2", "ig-3"]
    assert items[0].title == "AI tool demo" and items[0].author_median_views == 200_000
    assert items[2].views is None and items[2].author_median_likes == 1000
    assert instagram.parse_discovery({}, "@acme") == []


def test_fetch_instagram_hides_error_details(capsys):
    def boom(url, params):
        raise OSError("token=SECRET")
    assert instagram.fetch_instagram(["@a"], "1", "SECRET", fetch=boom) == []
    assert "SECRET" not in capsys.readouterr().err


def test_ratio_falls_back_to_likes_and_x_minimum():
    photo = make("YouTube", views=None, likes=3000, median=None)
    photo = photo.__class__(**{**photo.__dict__, "author_median_likes": 1000.0})
    assert outlier_ratio(photo) == 3.0
    tweet = x.parse_tweet(_tweet("1", 499), "@a", {})
    assert not meets_minimum(tweet)
    assert meets_minimum(x.parse_tweet(_tweet("2", 500), "@a", {}))
