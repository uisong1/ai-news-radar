"""선별 기준 고치기 (docs/plans/selection-fix.plan.md) 1~6번."""
from dataclasses import replace
from datetime import date
from types import SimpleNamespace

from radar import __main__ as cli
from radar import classify
from radar.score import pooled_cross_flags, score_items
from radar.select import is_english, meets_minimum
from radar.sources import youtube
from radar.vault import candidate_ids, parse_front, render_note, with_selection
from tests.radar.helpers import NOW, make


# 1. 검색 영상도 배수: 같은 플랫폼에서 배수와 조회수를 섞지 않는다
def test_items_without_ratio_do_not_beat_outliers_by_raw_views():
    outlier = make(raw_id="o", views=60_000, median=10_000.0)      # 평소의 6배
    big_no_median = make(raw_id="b", views=2_000_000, median=None)  # 배수 모름
    normal = make(raw_id="n", views=60_000, median=60_000.0)        # 평소 그대로
    ranked = [s.item.item_id for s in score_items([big_no_median, normal, outlier], NOW)]
    assert ranked[0] == "yt-o"


def test_uploads_playlist_from_channel_id():
    assert youtube.uploads_playlist_of("UCabc") == "UUabc"
    assert youtube.uploads_playlist_of("bad") is None


def test_search_recent_attaches_channel_median():
    def fetch(url, params):
        if url.endswith("/search"):
            return {"items": [{"id": {"videoId": "v1"}}]}
        if url.endswith("/playlistItems"):
            return {"items": [{"contentDetails": {"videoId": f"p{i}"}} for i in range(3)]}
        ids = params["id"].split(",")
        views = {"v1": "90000", "p0": "10000", "p1": "20000", "p2": "30000"}
        return {"items": [{"id": i, "snippet": {"title": "Claude tips", "channelId": "UCx",
                                                 "publishedAt": "2026-12-20T00:00:00Z"},
                           "statistics": {"viewCount": views[i]}} for i in ids]}

    cache = {}
    items = youtube.search_recent("q", "K", NOW, fetch, cache)
    assert items[0].author_median_views == 20_000.0 and cache == {"UCx": 20_000.0}


# 2. 감시 채널은 배수 2배면 통과
def test_watchlist_item_passes_on_ratio_not_absolute_views():
    small_hot = replace(make(views=30_000, median=10_000.0), from_watchlist=True)
    small_cold = replace(make(views=30_000, median=20_000.0), from_watchlist=True)
    search_small = make(views=30_000, median=10_000.0)
    assert meets_minimum(small_hot)
    assert not meets_minimum(small_cold)
    assert not meets_minimum(search_small)


# 3. 언어
def test_is_english_uses_language_code_then_title():
    assert is_english(replace(make(), language="en-US"))
    assert not is_english(replace(make(), language="vi"))
    assert not is_english(make(title="Tít thử dùng ChatGPT và cái kết"))
    assert not is_english(make(title="클로드 코드 꿀팁"))
    assert is_english(make(title="Claude Code tips 🤯 #shorts"))


# 4. 소재 분류
def test_classify_keeps_release_and_howto_and_unknowns():
    scored = score_items([make(raw_id="a"), make(raw_id="b"), make(raw_id="c")], NOW)
    reply = {"items": [{"id": "yt-a", "category": "drama"}, {"id": "yt-b", "category": "howto"},
                       {"id": "nope", "category": "release"}, "junk"]}
    kept = classify.filter_on_topic(scored, "k", "m", ask=lambda s, u: reply)
    assert {s.item.item_id for s in kept} == {"yt-b", "yt-c"}


def test_classify_failure_or_no_key_keeps_everything():
    scored = score_items([make(raw_id="a")], NOW)

    def boom(s, u):
        raise RuntimeError("503")

    assert classify.filter_on_topic(scored, "k", "m", ask=boom) == scored
    assert classify.filter_on_topic(scored, "", "m") == scored


def test_parse_categories_maps_unknown_category_to_other():
    assert classify.parse_categories({"items": [{"id": "x", "category": "lol"}]}, {"x"}) == {"x": "other"}


# 5. 교차 화제는 상위 pool 안에서만
def test_cross_only_counts_within_pool():
    yt = make(raw_id="a", title="Claude update")
    hn_low = make("HN", raw_id="h", title="Claude thing", views=None, likes=100, median=None)
    flags = pooled_cross_flags([yt, hn_low], base=[0.9, 0.1], pool=1)
    assert flags == [False, False]
    assert pooled_cross_flags([yt, hn_low], base=[0.9, 0.1], pool=2) == [True, True]


# 6. 대본 실패 시 다음 후보
def _note(tmp_path, day):
    items = [make(raw_id=r, views=v) for r, v in (("a", 90_000), ("b", 80_000), ("c", 70_000), ("d", 60_000))]
    path = tmp_path / "vault" / "수집" / f"{day.isoformat()}.md"
    path.parent.mkdir(parents=True)
    path.write_text(render_note(day, 4, score_items(items, NOW), "yt-b"), encoding="utf-8")
    return path


def test_candidate_ids_selected_first_then_rank(tmp_path):
    text = _note(tmp_path, date(2026, 12, 21)).read_text(encoding="utf-8")
    assert candidate_ids(text, 3)[0] == "yt-b" and len(candidate_ids(text, 3)) == 3


def test_with_selection_replaces_front_matter():
    text = "---\ndate: 2026-12-21\nselected: yt-a\n---\n# x\n"
    assert parse_front(with_selection(text, "yt-c"))["selected"] == "yt-c"
    assert with_selection("no front", "yt-c") == "no front"


def test_produce_falls_back_to_next_candidate(tmp_path, monkeypatch):
    day = date(2026, 12, 21)
    note = _note(tmp_path, day)
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    tried = []

    def make_fn(d, root, key, model, item_id=None):
        tried.append(item_id)
        if len(tried) == 1:
            return None              # 사실 부족
        if len(tried) == 2:
            raise ValueError("1인칭")  # 규칙 위반
        return root / "scripts" / "x.md"

    args = SimpleNamespace(root=str(tmp_path), date=day.isoformat())
    rc = cli.run_produce(args, make=make_fn, analyze_fn=lambda *a: True)
    assert rc == 0 and len(tried) == 3 and tried[0] == "yt-b"
    assert parse_front(note.read_text(encoding="utf-8"))["selected"] == tried[2]


def test_produce_gives_up_after_max_tries(tmp_path, monkeypatch):
    day = date(2026, 12, 21)
    _note(tmp_path, day)
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    calls = []
    args = SimpleNamespace(root=str(tmp_path), date=day.isoformat())
    rc = cli.run_produce(args, make=lambda *a, **k: calls.append(1), analyze_fn=lambda *a: True)
    assert rc == 1 and len(calls) == 3


def test_produce_only_selected_tries_just_the_chosen_item(tmp_path, monkeypatch):
    day = date(2026, 12, 21)
    note = _note(tmp_path, day)
    before = parse_front(note.read_text(encoding="utf-8")).get("selected")
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    tried = []
    args = SimpleNamespace(root=str(tmp_path), date=day.isoformat(), only_selected=True)
    rc = cli.run_produce(args, make=lambda d, r, k, m, item_id=None: tried.append(item_id), analyze_fn=lambda *a: True)
    assert rc == 1 and tried == ["yt-b"]
    assert parse_front(note.read_text(encoding="utf-8")).get("selected") == before


def test_classify_drops_unclassified_tail_once_classification_worked(monkeypatch):
    from radar import settings
    monkeypatch.setattr(settings, "CLASSIFY_POOL", 1)
    scored = score_items([make(raw_id="a", views=90_000), make(raw_id="b", views=60_000)], NOW)
    kept = classify.filter_on_topic(scored, "k", "m", ask=lambda s, u: {"items": []})
    assert [s.item.item_id for s in kept] == [scored[0].item.item_id]


def test_classify_fills_with_other_but_never_drama(monkeypatch):
    from radar import settings
    monkeypatch.setattr(settings, "TOP_N", 3)
    scored = score_items([make(raw_id=c, views=v) for c, v in (("a", 90_000), ("b", 80_000), ("c", 70_000), ("d", 60_000))], NOW)
    reply = {"items": [{"id": "yt-a", "category": "drama"}, {"id": "yt-b", "category": "release"},
                       {"id": "yt-c", "category": "other"}, {"id": "yt-d", "category": "other"}]}
    kept = classify.filter_on_topic(scored, "k", "m", ask=lambda s, u: reply)
    assert {s.item.item_id for s in kept} == {"yt-b", "yt-c", "yt-d"}


def test_produce_stops_starting_new_candidates_after_cutoff(tmp_path, monkeypatch):
    from radar import settings
    day = date(2026, 12, 21)
    _note(tmp_path, day)
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    ticks = iter([0, settings.PRODUCE_NEW_CANDIDATE_CUTOFF_S + 1, settings.PRODUCE_NEW_CANDIDATE_CUTOFF_S + 1])
    calls = []
    args = SimpleNamespace(root=str(tmp_path), date=day.isoformat())
    rc = cli.run_produce(args, make=lambda *a, **k: calls.append(1), analyze_fn=lambda *a: True,
                         clock=lambda: next(ticks))
    assert rc == 1 and len(calls) == 1


def test_filter_on_topic_drops_ask_hn_even_when_classify_fails():
    from radar.classify import filter_on_topic, is_discussion
    from radar.score import score_items
    items = [make(raw_id="a", title="Ask HN: Where did you move to from Claude Code"),
             make(raw_id="b", title="Introducing Claude X")]
    scored = score_items(items, NOW)

    def boom(s, u):
        raise TimeoutError("slow")
    kept = filter_on_topic(scored, "k", "m", ask=boom)
    assert [s.item.title for s in kept] == ["Introducing Claude X"]
    assert is_discussion("tell hn: x") and not is_discussion("Show HN: my tool")
