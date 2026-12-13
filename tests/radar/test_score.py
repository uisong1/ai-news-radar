from radar.score import cross_flags, outlier_ratio, percentiles, score_items, topics_of, velocity
from tests.radar.helpers import NOW, make


def test_outlier_ratio_uses_channel_median():
    assert outlier_ratio(make(views=60_000, median=20_000)) == 3.0
    assert outlier_ratio(make(platform="HN", views=None, likes=200, median=None)) is None
    assert outlier_ratio(make(median=0)) is None


def test_velocity_per_hour_with_floor_of_one_hour():
    assert velocity(make(views=48_000, hours=24), NOW) == 2000
    assert velocity(make(views=500, hours=0.2), NOW) == 500


def test_velocity_uses_points_for_hn():
    assert velocity(make(platform="HN", views=None, likes=240, hours=12), NOW) == 20


def test_percentiles_handles_ties_and_single():
    assert percentiles([5]) == [1.0]
    assert percentiles([1, 3, 2]) == [0.0, 1.0, 0.5]
    assert percentiles([2, 2, 1]) == [1.0, 1.0, 0.0]
    assert percentiles([]) == []


def test_topics_of_finds_tool_names_case_insensitive():
    assert topics_of("Claude beats GPT at coding") == {"claude", "gpt"}
    assert topics_of("nothing here") == frozenset()


def test_cross_flags_only_across_platforms():
    items = [
        make("YouTube", "a", "Claude Code tips"),
        make("HN", "b", "Claude 5 released", views=None, likes=300, median=None),
        make("YouTube", "c", "Gemini trick"),
        make("YouTube", "d", "Gemini again"),
    ]
    assert cross_flags(items) == [True, True, False, False]


def test_score_items_ranks_outlier_first_and_explains():
    items = [
        make(raw_id="small", views=60_000, median=50_000, title="AI tool A"),
        make(raw_id="big", views=200_000, median=20_000, title="AI tool B"),
    ]
    scored = score_items(items, NOW)
    assert scored[0].item.item_id == "yt-big"
    assert "🔥 평소의 10.0배" in scored[0].reason
    assert 0 <= scored[-1].score <= scored[0].score <= 1


def test_score_items_is_per_platform_so_hn_points_do_not_compete_with_views():
    items = [
        make(raw_id="yt", views=60_000),
        make("HN", "hn", "AI story", views=None, likes=150, median=None),
    ]
    scores = {s.item.item_id: s.score for s in score_items(items, NOW)}
    assert scores["yt-yt"] == scores["hn-hn"]
