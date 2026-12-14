from radar.score import score_items
from radar.select import dedupe, filter_items, is_ai_topic, is_fresh, meets_minimum, pick
from tests.radar.helpers import NOW, make


def test_is_fresh_boundaries():
    assert not is_fresh(make(hours=5.9), NOW)
    assert is_fresh(make(hours=6), NOW)
    assert is_fresh(make(hours=72), NOW)
    assert not is_fresh(make(hours=73), NOW)


def test_is_ai_topic_word_boundary():
    assert is_ai_topic("A new AI agent")
    assert not is_ai_topic("Painting the chair")  # 'ai' inside a word


def test_meets_minimum_per_platform():
    assert meets_minimum(make(views=50_000))
    assert not meets_minimum(make(views=49_999))
    assert meets_minimum(make("HN", views=None, likes=100, median=None))
    assert not meets_minimum(make("HN", views=None, likes=99, median=None))


def test_dedupe_by_id_and_url():
    a = make(raw_id="1", url="https://x.com/p/")
    b = make(raw_id="1", url="https://other")
    c = make(raw_id="2", url="https://X.com/p")
    assert dedupe([a, b, c]) == [a]


def test_filter_items_drops_seen_urls():
    a = make(raw_id="1", url="https://a.com")
    b = make(raw_id="2", url="https://b.com")
    assert filter_items([a, b], NOW, seen_urls={"https://a.com"}) == [b]


def test_pick_skips_recent_topics_then_falls_back():
    scored = score_items([
        make(raw_id="c", title="Claude tool", views=500_000),
        make(raw_id="g", title="Gemini tool", views=60_000),
    ], NOW)
    assert pick(scored, frozenset({"claude"})).item.item_id == "yt-g"
    assert pick(scored, frozenset({"claude", "gemini"})).item.item_id == "yt-c"
    assert pick([], frozenset()) is None
