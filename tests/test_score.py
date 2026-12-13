from datetime import datetime, timezone

import pytest

from conftest import make_item
from radar.score import is_cross_topic, multiplier, percentile_ranks, score_items, velocity


def test_multiplier():
    assert multiplier(make_item(views=100_000, author_median_views=20_000)) == 5.0
    assert multiplier(make_item(author_median_views=None)) is None
    assert multiplier(make_item(author_median_views=0)) is None
    assert multiplier(make_item(platform="hn", views=None)) is None


def test_velocity(now):
    item = make_item(views=110_000, published_at=datetime(2026, 12, 13, 0, 0, tzinfo=timezone.utc))
    assert velocity(item, now) == pytest.approx(5_000)  # 22시간
    hn_item = make_item(platform="hn", views=None, likes=220)
    assert velocity(hn_item, now) == pytest.approx(10)


def test_percentile_ranks():
    assert percentile_ranks([1, 3, 2]) == [0.0, 1.0, 0.5]
    assert percentile_ranks([5, 5]) == [0.5, 0.5]
    assert percentile_ranks([None, 2]) == [0.0, 1.0]
    assert percentile_ranks([7]) == [1.0]
    assert percentile_ranks([]) == []


def test_cross_topic_needs_other_platform_within_24h():
    yt = make_item()
    same_platform = make_item(item_id="x2")
    hn_close = make_item(platform="hn", item_id="h1", published_at=datetime(2026, 12, 13, 20, tzinfo=timezone.utc))
    hn_far = make_item(platform="hn", item_id="h2", published_at=datetime(2026, 12, 14, 1, tzinfo=timezone.utc))
    hn_other_tool = make_item(platform="hn", item_id="h3", keywords=("gemini",))
    assert not is_cross_topic(yt, [yt, same_platform])
    assert is_cross_topic(yt, [yt, hn_close])
    assert not is_cross_topic(yt, [yt, hn_far])
    assert not is_cross_topic(yt, [yt, hn_other_tool])
    assert not is_cross_topic(make_item(keywords=()), [hn_close])


def test_score_items_weights(now):
    big = make_item(item_id="big", views=500_000, author_median_views=50_000)    # 10배
    small = make_item(item_id="small", views=60_000, author_median_views=60_000, keywords=("gemini",))  # 1배
    hn_item = make_item(platform="hn", item_id="h", views=None, likes=300, keywords=("claude",))
    scored = {s.item.item_id: s for s in score_items([big, small, hn_item], now)}
    assert scored["big"].score == pytest.approx(0.5 + 0.3 + 0.2)  # 둘 다 1등 + 교차 화제
    assert scored["small"].score == pytest.approx(0.0)
    assert scored["h"].score == pytest.approx(1.0)  # HN 혼자: 백분위 1 + 교차
    assert scored["big"].multiplier == 10.0
