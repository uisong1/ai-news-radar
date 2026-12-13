from datetime import datetime, timezone

from conftest import make_item
from radar.score import Scored
from radar.select import dedupe, passes, pick, top_n


def at(hours_before_now):
    from conftest import NOW
    from datetime import timedelta
    return NOW - timedelta(hours=hours_before_now)


def test_freshness_boundaries(now):
    assert not passes(make_item(published_at=at(5.9)), now)
    assert passes(make_item(published_at=at(6)), now)
    assert passes(make_item(published_at=at(72)), now)
    assert not passes(make_item(published_at=at(72.1)), now)


def test_minimums(now):
    assert not passes(make_item(views=49_999), now)
    assert passes(make_item(views=50_000), now)
    assert not passes(make_item(views=None), now)
    assert not passes(make_item(platform="hn", views=None, likes=99), now)
    assert passes(make_item(platform="hn", views=None, likes=100), now)


def test_ai_topic_and_covered(now):
    assert not passes(make_item(title="Best pasta recipe", keywords=()), now)
    covered = frozenset({"https://www.youtube.com/watch?v=x1"})
    assert not passes(make_item(), now, covered)
    hn_item = make_item(platform="hn", views=None, likes=200, url="https://a.com",
                        discussion_url="https://news.ycombinator.com/item?id=1")
    assert not passes(hn_item, now, frozenset({"https://news.ycombinator.com/item?id=1"}))


def test_dedupe_keeps_first():
    a = make_item(title="first")
    b = make_item(title="second")
    c = make_item(platform="hn", title="hn")
    assert [i.title for i in dedupe([a, b, c])] == ["first", "hn"]


def _scored(item_id, score, velocity=1.0, keywords=("claude",)):
    return Scored(make_item(item_id=item_id, keywords=keywords), None, velocity, False, score)


def test_top_n_orders_by_score_then_velocity():
    ranked = top_n([_scored("a", 0.5), _scored("b", 0.9), _scored("c", 0.5, velocity=9)], n=2)
    assert [s.item.item_id for s in ranked] == ["b", "c"]


def test_pick_skips_recent_tools():
    ranked = [_scored("a", 0.9), _scored("b", 0.8, keywords=("gemini",)), _scored("c", 0.7, keywords=())]
    assert pick(ranked, frozenset()).item.item_id == "a"
    assert pick(ranked, frozenset({"claude"})).item.item_id == "b"
    assert pick(ranked, frozenset({"claude", "gemini"})).item.item_id == "c"
    assert pick([], frozenset()) is None
