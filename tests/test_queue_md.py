import re
from datetime import date

from conftest import make_item
from radar.queue_md import korean_number, parse_selected_keywords, recent_selected_keywords, render
from radar.score import Scored

DAY = date(2026, 12, 14)


def test_korean_number():
    assert korean_number(950) == "950"
    assert korean_number(12_345) == "1.2만"
    assert korean_number(1_200_000) == "120만"


def test_render_table_and_front_matter():
    hot = Scored(make_item(title="Claude | new [beta]"), 5.0, 4_545.0, True, 0.95)
    hn_entry = Scored(make_item(platform="hn", item_id="99", views=None, likes=300, url="https://a.com",
                                discussion_url="https://news.ycombinator.com/item?id=99"), None, 12.0, False, 0.4)
    text = render(DAY, [hot, hn_entry], hot, {"youtube": 30, "hn": 80}, 12, ["메모 한 줄"])
    assert text.startswith("---\ndate: 2026-12-14\ncollected: 110\npassed: 12\nselected: \"youtube-x1\"\n")
    assert 'selected_keywords: ["claude"]' in text
    assert "- 메모 한 줄" in text
    assert "Claude \\| new \\[beta\\]" in text
    assert "🔥 평소의 5.0배" in text and "교차 화제(claude)" in text
    assert "[[분석/2026-12-14-youtube-x1]]" in text
    assert "([토론](https://news.ycombinator.com/item?id=99))" in text
    assert "300점" in text
    rows = [line for line in text.splitlines() if line.startswith("| ")]
    assert len(rows) == 3  # 헤더 + 2줄
    assert all(len(re.findall(r"(?<!\\)\|", row)) == 7 for row in rows)  # 칸 6개 유지 (이스케이프된 | 제외)


def test_render_empty():
    text = render(DAY, [], None, {"youtube": 0, "hn": 0}, 0, [])
    assert "selected: null" in text
    assert "통과한 소식이 없어요" in text


def test_recent_selected_keywords(tmp_path):
    hot = Scored(make_item(keywords=("claude", "anthropic")), 5.0, 1.0, False, 1.0)
    (tmp_path / "2026-12-10.md").write_text(render(date(2026, 12, 10), [hot], hot, {}, 1, []), encoding="utf-8")
    (tmp_path / "2026-11-20.md").write_text('---\nselected_keywords: ["gemini"]\n---\n', encoding="utf-8")
    (tmp_path / "2026-12-14.md").write_text('---\nselected_keywords: ["sora"]\n---\n', encoding="utf-8")
    assert recent_selected_keywords(tmp_path, DAY) == frozenset({"claude", "anthropic"})
    assert parse_selected_keywords("selected_keywords: not json") == ()
