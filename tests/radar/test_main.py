from dataclasses import replace
from datetime import timedelta

import radar.__main__ as cli
from radar.vault import parse_front, parse_rows
from tests.radar.helpers import make


def test_collect_writes_today_note_and_keeps_dashboard_choice(tmp_path, monkeypatch):
    def fake_collect(now, watchlist):
        return [
            replace(make(raw_id="a", title="Claude agent demo", views=300_000, url="https://a.com"),
                    published_at=now - timedelta(hours=20)),
            replace(make(raw_id="b", title="Gemini AI trick", views=80_000, url="https://b.com"),
                    published_at=now - timedelta(hours=20)),
        ]

    monkeypatch.setattr(cli, "collect_all", fake_collect)
    args = ["collect", "--vault", str(tmp_path), "--watchlist", str(tmp_path / "none.csv")]
    assert cli.main(args) == 0
    note = next((tmp_path / "수집").glob("*.md"))
    text = note.read_text(encoding="utf-8")
    assert parse_front(text)["selected"] == "yt-a"
    assert [r["id"] for r in parse_rows(text)] == ["yt-a", "yt-b"]

    # 대시보드가 선택을 바꾼 뒤 다시 돌려도 유지
    note.write_text(text.replace("selected: yt-a", "selected: yt-b"), encoding="utf-8")
    assert cli.main(args) == 0
    assert parse_front(note.read_text(encoding="utf-8"))["selected"] == "yt-b"


def test_collect_fails_without_writing_when_nothing_collected(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "collect_all", lambda now, wl: [])
    assert cli.main(["collect", "--vault", str(tmp_path)]) == 1
    assert not (tmp_path / "수집").exists()
