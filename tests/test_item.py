from datetime import datetime, timezone

from conftest import load
from radar.item import find_tool_keywords, is_ai_topic, parse_iso_datetime, parse_iso_duration, to_int
from radar.sources import hn
from radar.sources.youtube import median_views, uploads_playlist_id, video_item


def test_tool_keywords_whole_word_only():
    assert find_tool_keywords("Claude and ChatGPT compared") == ("claude", "chatgpt")
    assert find_tool_keywords("Cursorless editing") == ()


def test_ai_topic():
    assert is_ai_topic("New AI model from Google")
    assert is_ai_topic("Gemini 3 is out")
    assert is_ai_topic("인공지능이 바꾼 일상")
    assert not is_ai_topic("Fair use and the airline industry")  # 'ai'가 단어 안에만 있음


def test_parsers():
    assert parse_iso_datetime("2026-12-13T00:00:00Z") == datetime(2026, 12, 13, tzinfo=timezone.utc)
    assert parse_iso_datetime("어제") is None
    assert parse_iso_datetime(None) is None
    assert parse_iso_duration("PT1M5S") == 65
    assert parse_iso_duration("P1DT1S") == 86401
    assert parse_iso_duration("PT") is None
    assert parse_iso_duration(42) is None
    assert to_int("123") == 123 and to_int(5) == 5
    assert to_int("1.5") is None and to_int(True) is None and to_int(None) is None


def test_hn_items_skip_bad_hits():
    items = hn.items_from_response(load("hn_sample.json"))
    assert [i.item_id for i in items] == ["46100001", "46100002", "46100003"]
    show = items[1]
    assert show.url == show.discussion_url == "https://news.ycombinator.com/item?id=46100002"
    assert items[0].likes == 640 and items[0].views is None
    assert items[0].keywords == ("claude",)


def test_hn_bad_response():
    assert hn.items_from_response({"oops": 1}) == []
    assert hn.items_from_response(None) == []


def test_youtube_video_item():
    videos = load("youtube_videos.json")["items"]
    item = video_item(videos[0], 50_000)
    assert item.views == 400_000 and item.duration_s == 58 and item.author_median_views == 50_000
    assert item.url == "https://www.youtube.com/watch?v=vidAAA11111"
    assert video_item(videos[1], None).likes is None
    assert video_item(videos[2], None) is None
    assert video_item({"id": "x"}, None) is None


def test_youtube_helpers():
    assert median_views([10, None, 30, 20]) == 20
    assert median_views([None]) is None
    assert uploads_playlist_id({"contentDetails": {"relatedPlaylists": {"uploads": "UUaaa"}}}) == "UUaaa"
    assert uploads_playlist_id({"contentDetails": "?"}) is None
