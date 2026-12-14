from datetime import datetime

from dashboard import vault

QUEUE = """---
date: 2026-12-21
collected: 3
selected: b
---
# 제목

| 순위 | id | 플랫폼 | 제목 | 링크 | 조회 |
|---|---|---|---|---|---|
| 1 | a | YouTube | 첫째 | https://a.example | 10 |
| 2 | b | HN | 둘째 | javascript:alert(1) | |
| 3 |  | HN | id 없음 | https://c.example | 5 |
"""


def test_parse_frontmatter_reads_keys_and_body():
    meta, body = vault.parse_frontmatter(QUEUE)
    assert meta == {"date": "2026-12-21", "collected": "3", "selected": "b"}
    assert body.startswith("# 제목")


def test_parse_frontmatter_without_header_returns_text():
    assert vault.parse_frontmatter("본문만") == ({}, "본문만")


def test_set_frontmatter_value_replaces_existing_key():
    out = vault.set_frontmatter_value(QUEUE, "selected", "a")
    assert vault.parse_frontmatter(out)[0]["selected"] == "a"
    assert out.count("selected:") == 1
    assert out.endswith(QUEUE.split("---\n", 2)[2])


def test_set_frontmatter_value_adds_missing_key_and_header():
    out = vault.set_frontmatter_value("---\ndate: x\n---\n본문", "selected", "a")
    assert vault.parse_frontmatter(out)[0] == {"date": "x", "selected": "a"}
    out2 = vault.set_frontmatter_value("본문", "selected", "a")
    assert vault.parse_frontmatter(out2) == ({"selected": "a"}, "본문")


def test_parse_table_pads_short_rows():
    rows = vault.parse_table("| a | b |\n|---|---|\n| 1 |\n끝")
    assert rows == [{"a": "1", "b": ""}]


def test_parse_table_none_found():
    assert vault.parse_table("표 없음\n| 이건 | 머리만 |") == []


def test_parse_queue_drops_rows_without_id_and_bad_links():
    q = vault.parse_queue(QUEUE, "2026-12-21")
    assert [c.item_id for c in q.candidates] == ["a", "b"]
    assert q.candidates[1].link == ""
    assert q.candidates[0].extra == {"조회": "10"}
    assert q.selected_id == "b"


def test_parse_queue_defaults_to_first_when_selected_missing_or_unknown():
    text = QUEUE.replace("selected: b", "selected: zzz")
    assert vault.parse_queue(text, "d").selected_id == "a"
    assert vault.parse_queue("빈 파일", "d").selected_id is None


def test_captions_roundtrip_and_unknown_sections_ignored():
    text = "## YouTube\n\n유튜브 글\n\n## 모름\n버려짐\n## X\n엑스"
    caps = vault.parse_captions(text)
    assert caps == {"YouTube": "유튜브 글", "인스타": "", "틱톡": "", "X": "엑스"}
    assert vault.parse_captions(vault.render_captions(caps)) == caps


def _req(**kw):
    base = dict(platforms=("YouTube",), privacy={"YouTube": "private"}, consent=True)
    base.update(kw)
    return vault.PublishRequest(**base)


def test_validate_publish_ok():
    assert vault.validate_publish(_req()) == []


def test_validate_publish_requires_platform_privacy_and_consent():
    assert vault.validate_publish(_req(platforms=(), privacy={}))
    assert vault.validate_publish(_req(privacy={}))
    assert vault.validate_publish(_req(privacy={"YouTube": "everyone"}))
    assert vault.validate_publish(_req(consent=False))
    assert vault.validate_publish(_req(platforms=("페북",), privacy={"페북": "public"}))


def test_publish_log_entry_says_no_upload():
    entry = vault.publish_log_entry(_req(), "a", datetime(2026, 12, 21, 20, 0))
    assert "2026-12-21 20:00 시험 게시(업로드 안 함)" in entry
    assert "- YouTube: 비공개" in entry and "- 소재: a" in entry


def test_clean_human_line_single_line_and_capped():
    assert vault.clean_human_line(" 한\n 줄  ") == "한 줄"
    assert len(vault.clean_human_line("가" * 500)) == vault.HUMAN_LINE_MAX
