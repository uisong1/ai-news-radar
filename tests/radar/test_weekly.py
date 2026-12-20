from dataclasses import replace
from datetime import date

from radar import weekly
from tests.radar.helpers import NOW, make


def test_pick_group_orders_by_views_and_skips_long_and_excluded():
    a = make(raw_id="a", views=10)
    b = make(raw_id="b", views=30)
    long_ = replace(make(raw_id="c", views=99), duration_s=3600)
    used = make(raw_id="d", views=50)
    got = weekly.pick_group([a, b, long_, used, b], 5, {used.item_id})
    assert [i.item_id for i in got] == ["yt-b", "yt-a"]


def test_pick_group_limits_count():
    items = [make(raw_id=str(n), views=n) for n in range(5)]
    assert len(weekly.pick_group(items, 2, set())) == 2


def _fake_fetch(url, params):
    if url.endswith("/search"):
        return {"items": [{"id": {"videoId": "v1"}}, {"id": {}}, None]}
    return {"items": [{"id": "v1", "snippet": {"title": "Top AI tools", "channelTitle": "ch",
                                               "channelId": "c", "publishedAt": "2026-12-20T00:00:00Z"},
                       "statistics": {"viewCount": "1000"}, "contentDetails": {"duration": "PT5M"}}]}


def test_run_weekly_writes_report_and_groups_do_not_repeat(tmp_path):
    def fake_call(body, key):
        return {"steps": [{"content": [{"type": "text", "text": "- 주제: x"}]}]}

    path = weekly.run_weekly(date(2026, 12, 20), tmp_path, "yk", "gk", "m", NOW,
                             fetch=_fake_fetch, call=fake_call)
    text = path.read_text(encoding="utf-8")
    assert path.name == "2026-12-20.md" and path.parent.name == "주간분석"
    assert "[A1] Top AI tools" in text
    assert "[B1]" not in text  # 같은 영상은 B 묶음에 다시 안 들어감
    assert "videos: 1" in text


def test_run_weekly_returns_none_when_nothing_found(tmp_path):
    assert weekly.run_weekly(date(2026, 12, 20), tmp_path, "yk", "gk", "m", NOW,
                             fetch=lambda u, p: {}, call=None) is None


def test_analysis_failure_is_marked_not_fatal(tmp_path):
    def boom(body, key):
        raise RuntimeError("quota")

    path = weekly.run_weekly(date(2026, 12, 20), tmp_path, "yk", "gk", "m", NOW,
                             fetch=_fake_fetch, call=boom)
    text = path.read_text(encoding="utf-8")
    assert "(분석 실패)" in text and "요약 실패" in text


def test_budget_stops_new_analyses_but_still_writes_report(tmp_path):
    calls = []

    def fake_call(body, key):
        calls.append(body)
        return {"steps": [{"content": [{"type": "text", "text": "- 주제: x"}]}]}

    ticks = iter([0, 10_000, 10_000, 10_000, 10_000])
    path = weekly.run_weekly(date(2026, 12, 20), tmp_path, "yk", "gk", "m", NOW,
                             fetch=_fake_fetch, call=fake_call, clock=lambda: next(ticks), budget_s=60)
    text = path.read_text(encoding="utf-8")
    assert "(분석 실패)" in text            # 예산을 넘어 영상 분석은 건너뜀
    assert len(calls) == 1 and "x" in text  # 요약 호출 1번만


def test_daily_quota_stops_everything_and_keeps_report(tmp_path):
    from radar.analyze import QuotaExhausted
    calls = []

    def fake_call(body, key):
        calls.append(body)
        raise QuotaExhausted("하루 한도")

    path = weekly.run_weekly(date(2026, 12, 20), tmp_path, "yk", "gk", "m", NOW,
                             fetch=_fake_fetch, call=fake_call, clock=lambda: 0, budget_s=60)
    text = path.read_text(encoding="utf-8")
    assert len(calls) == 1 and "하루 한도 초과" in text
