import pytest

from radar.publish import instagram, tiktok, x, youtube
from radar.publish.base import PublishError

from .conftest import FakeHTTP, ok


def nosleep(_):
    pass


def test_youtube_resumable_upload(make_post):
    http = FakeHTTP([
        ("POST", "upload/youtube", ok(headers={"location": "https://up/1"})),
        ("PUT", "https://up/1", ok({"id": "abc"})),
    ])
    url = youtube.upload(make_post("unlisted"), "tok", request=http)
    assert url == "https://youtube.com/shorts/abc"
    first = http.calls[0]
    assert first["json"]["status"]["privacyStatus"] == "unlisted"
    assert first["headers"]["X-Upload-Content-Length"] == "1000"
    assert http.calls[1]["data"] == b"v" * 1000


def test_youtube_error_is_readable(make_post):
    http = FakeHTTP([("POST", "upload/youtube",
                      ok({"error": {"message": "quotaExceeded"}}, status=403))])
    with pytest.raises(PublishError, match="quotaExceeded"):
        youtube.upload(make_post(), "tok", request=http)


def test_tiktok_chunk_plan():
    assert tiktok.chunk_plan(1000) == (1000, 1)
    mb = 1024 * 1024
    assert tiktok.chunk_plan(25 * mb) == (10 * mb, 2)
    assert tiktok.ranges(25 * mb, 10 * mb, 2) == [(0, 10 * mb - 1), (10 * mb, 25 * mb - 1)]


def test_tiktok_direct_post_self_only(make_post):
    http = FakeHTTP([
        ("POST", "creator_info", ok({"data": {"privacy_level_options": ["SELF_ONLY"]},
                                     "error": {"code": "ok"}})),
        ("POST", "video/init", ok({"data": {"publish_id": "p1", "upload_url": "https://up/t"},
                                   "error": {"code": "ok"}})),
        ("PUT", "https://up/t", ok(status=201)),
        ("POST", "status/fetch", [ok({"data": {"status": "PROCESSING_UPLOAD"}}),
                                  ok({"data": {"status": "PUBLISH_COMPLETE"}})]),
    ])
    url = tiktok.upload(make_post("private"), "tok", request=http, sleep=nosleep)
    assert "p1" in url
    init = next(c for c in http.calls if "video/init" in c["url"])["json"]
    assert init["post_info"]["privacy_level"] == "SELF_ONLY"
    put = next(c for c in http.calls if c["method"] == "PUT")
    assert put["headers"]["Content-Range"] == "bytes 0-999/1000"


def test_tiktok_refuses_privacy_not_offered(make_post):
    http = FakeHTTP([("POST", "creator_info",
                      ok({"data": {"privacy_level_options": ["SELF_ONLY"]}}))])
    with pytest.raises(PublishError, match="고를 수 없는"):
        tiktok.upload(make_post("public"), "tok", request=http, sleep=nosleep)


def test_instagram_reels_flow(make_post):
    http = FakeHTTP([
        ("POST", "/42/media_publish", ok({"id": "m9"})),
        ("POST", "/42/media", ok({"id": "c1"})),
        ("POST", "rupload.facebook.com", ok({"success": True})),
        ("GET", "c1?fields=status_code", [ok({"status_code": "IN_PROGRESS"}),
                                          ok({"status_code": "FINISHED"})]),
        ("GET", "m9?fields=permalink", ok({"permalink": "https://instagram.com/reel/x"})),
    ])
    url = instagram.upload(make_post("public"), {"access_token": "t", "user_id": "42"},
                           request=http, sleep=nosleep)
    assert url == "https://instagram.com/reel/x"
    up = next(c for c in http.calls if "rupload" in c["url"])
    assert up["headers"]["file_size"] == "1000" and up["headers"]["Authorization"] == "OAuth t"


def test_instagram_only_public(make_post):
    with pytest.raises(PublishError, match="공개"):
        instagram.upload(make_post("private"), {"access_token": "t", "user_id": "1"})


def test_x_text_drops_links():
    assert x.tweet_text("새 모델  https://a.b/c 나왔어요") == "새 모델 나왔어요"
    assert len(x.tweet_text("가" * 400)) == 280


def test_x_chunked_upload_then_post(make_post):
    http = FakeHTTP([
        ("POST", "media/upload/initialize", ok({"data": {"id": "77"}})),
        ("POST", "/append", ok(status=204)),
        ("POST", "/finalize", ok({"data": {"id": "77", "processing_info": {
            "state": "pending", "check_after_secs": 1}}})),
        ("GET", "command=STATUS", ok({"data": {"processing_info": {"state": "succeeded"}}})),
        ("POST", "/tweets", ok({"data": {"id": "999"}}, status=201)),
    ])
    url = x.upload(make_post("public"), "tok", request=http, sleep=nosleep)
    assert url == "https://x.com/i/web/status/999"
    tweet = http.calls[-1]["json"]
    assert tweet["media"]["media_ids"] == ["77"] and "http" not in tweet["text"]


def test_missing_video_fails_before_network(tmp_path, make_post):
    from radar.publish.base import Post
    post = Post(tmp_path / "없음.mp4", "t", "c", "private")
    with pytest.raises(PublishError, match="영상 파일"):
        youtube.upload(post, "tok", request=FakeHTTP([]))


def test_tiktok_uses_app_options(make_post):
    from radar.publish.base import Post
    post = make_post("private")
    post = Post(post.video, post.title, post.caption, "private",
                {"privacy_level": "SELF_ONLY", "disable_comment": True, "brand_organic_toggle": False})
    info = tiktok.post_info(post, "SELF_ONLY")
    assert info["disable_comment"] is True and info["brand_organic_toggle"] is False
