from datetime import date

from radar.score import score_items
from radar.vault import (existing_selection, parse_front, parse_rows, recent_history,
                         render_note, note_path)
from tests.radar.helpers import NOW, make

DAY = date(2026, 12, 22)


def _note(selected="yt-b"):
    top = score_items([make(raw_id="a", title="Claude | pipes", views=90_000),
                       make(raw_id="b", title="Gemini tool", views=60_000)], NOW)
    return render_note(DAY, 143, top, selected)


def test_render_note_matches_dashboard_contract():
    text = _note()
    front = parse_front(text)
    assert front == {"date": "2026-12-22", "collected": "143", "selected": "yt-b"}
    rows = parse_rows(text)
    assert [r["id"] for r in rows] == ["yt-a", "yt-b"]
    assert rows[0]["제목"] == "Claude ｜ pipes"
    assert rows[0]["분석"] == "[[분석/2026-12-22-yt-a]]"
    assert {"순위", "id", "플랫폼", "제목", "링크"} <= rows[0].keys()


def test_render_note_empty():
    text = render_note(DAY, 0, [], None)
    assert "selected" not in parse_front(text)
    assert parse_rows(text) == []


def test_recent_history_reads_selected_rows_of_past_days(tmp_path):
    path = note_path(tmp_path, date(2026, 12, 21))
    path.parent.mkdir(parents=True)
    path.write_text(render_note(date(2026, 12, 21), 2, score_items(
        [make(raw_id="b", title="Gemini tool", url="https://g.com/")], NOW), "yt-b"), encoding="utf-8")
    urls, topics = recent_history(tmp_path, DAY, 14)
    assert urls == {"https://g.com"} and topics == {"gemini"}
    assert recent_history(tmp_path, date(2027, 2, 1), 14) == (frozenset(), frozenset())


def test_existing_selection_kept_only_if_still_listed(tmp_path):
    path = tmp_path / "n.md"
    assert existing_selection(path, {"yt-a"}) is None
    path.write_text(_note("yt-b"), encoding="utf-8")
    assert existing_selection(path, {"yt-a", "yt-b"}) == "yt-b"
    assert existing_selection(path, {"yt-a"}) is None


def test_watchlist_skips_comments_and_other_platforms(tmp_path):
    from radar.watchlist import load_handles
    p = tmp_path / "w.csv"
    p.write_text("# note\nplatform,handle,name,why\nyoutube,@a,A,x\nx,@b,B,y\nyoutube,,C,z\n", encoding="utf-8")
    assert load_handles(p, "youtube") == ["@a"]
    assert load_handles(tmp_path / "missing.csv", "youtube") == []
