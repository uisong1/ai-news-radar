from datetime import date

import pytest

from radar import llm, script, verify
from radar.run_script import claims_for, make_script
from radar.score import score_items
from radar.vault import note_path, render_note
from tests.radar.helpers import NOW, make

ANALYSIS = """---
id: yt-a
---
## 구조 유형
데모

## 확인할 사실
- 새 모델이 무료로 공개됨 — https://openai.com/blog/new-model — 한국 사용 가능
- 100만 토큰 문맥 — https://docs.example.com/guide/a, https://docs.example.com/guide/b
- 주소 없는 주장
"""
FILLER = " Other release notes and details about the product." * 12
PAGE = ("<html><script>var x=1</script><p>The new model is free for everyone starting today.</p>"
        f"<p>{FILLER}</p></html>")


def test_parse_json_reply_tolerates_fences_and_chatter():
    assert llm.parse_json_reply('```json\n{"a": 1}\n```') == {"a": 1}
    assert llm.parse_json_reply('네, 결과입니다: {"b": [1]} 끝') == {"b": [1]}
    with pytest.raises(ValueError):
        llm.parse_json_reply("없음")
    with pytest.raises(ValueError):
        llm.parse_json_reply(None)


def test_parse_claims_reads_only_its_section():
    claims = verify.parse_claims(ANALYSIS)
    assert [c.text for c in claims] == ["새 모델이 무료로 공개됨", "100만 토큰 문맥", "주소 없는 주장"]
    assert claims[0].urls == ("https://openai.com/blog/new-model",)
    assert claims[1].urls == ("https://docs.example.com/guide/a", "https://docs.example.com/guide/b")
    assert claims[2].urls == ()
    assert verify.parse_claims("## 다른 절\n- x") == []


def test_page_text_strips_scripts_and_tags():
    assert verify.page_text(PAGE).startswith("The new model is free for everyone starting today. Other")
    assert "var x" not in verify.page_text(PAGE)


def test_quote_must_really_be_in_page():
    text = verify.page_text(PAGE)
    assert verify.quote_in_page("model is  FREE for everyone", text)
    assert not verify.quote_in_page("model is paid for everyone", text)
    assert not verify.quote_in_page("free", text)  # 너무 짧음


def test_check_claim_rejects_hallucinated_quote_and_tries_next_url():
    claim = verify.Claim("무료 공개", ("https://ex.com/blog/bad-post", "https://ex.com/blog/good-post"))
    replies = iter([{"supported": True, "quote": "made up sentence here"},
                    {"supported": True, "quote": "free for everyone starting today", "korea": ""}])
    fact = verify.check_claim(claim, ask=lambda s, u: next(replies), fetch=lambda url: verify.page_text(PAGE))
    assert fact.url == "https://ex.com/blog/good-post"


def test_check_claim_survives_fetch_errors():
    def boom(url):
        raise OSError("404")
    assert verify.check_claim(verify.Claim("x", ("https://a",)), ask=lambda s, u: {}, fetch=boom) is None


def test_claims_for_adds_article_link_for_non_video():
    row = {"플랫폼": "HN", "링크": "https://article"}
    assert all("https://article" in c.urls for c in claims_for(row, ANALYSIS))
    assert claims_for({"플랫폼": "YouTube", "링크": "https://yt"}, ANALYSIS)[2].urls == ()


GOOD = {"structure": "데모", "title": "무료 공개된 새 모델", "cards": [f"카드 {i}" for i in range(1, 7)],
        "narration": [f"말 {i}" for i in range(1, 7)]}


def test_parse_script_validates_shape_length_and_first_person():
    assert script.parse_script(GOOD, "").cards[0] == "카드 1"
    with pytest.raises(ValueError):
        script.parse_script({**GOOD, "cards": GOOD["cards"][:5]}, "")
    with pytest.raises(ValueError):
        script.parse_script({**GOOD, "cards": ["가" * 61] + GOOD["cards"][1:]}, "")
    fp = {**GOOD, "cards": GOOD["cards"][:4] + ["직접 써 보니 빨라요"] + GOOD["cards"][5:]}
    with pytest.raises(ValueError):
        script.parse_script(fp, "")
    assert script.parse_script(fp, "3분 만에 회의록이 나왔어요").cards[4] == "직접 써 보니 빨라요"


def test_render_script_matches_card_format():
    s = script.parse_script(GOOD, "")
    facts = [verify.Fact("c", "https://openai.com/blog/new-model", "q", ""), verify.Fact("d", "https://openai.com/blog/new-model", "q", "")]
    text = script.render_script(date(2026, 12, 22), {"id": "yt-a"}, s, facts, None, "")
    assert "basis: 공식 데모 기준" in text and "structure: 데모" in text
    assert text.count("\n---\n") >= 7  # 앞머리 끝 + 카드 사이 + 출처 앞
    assert "(공식 데모 기준)" in text and text.count("출처: https://openai.com/blog/new-model") == 1
    with_shot = script.render_script(date(2026, 12, 22), {"id": "yt-a"}, s, facts, "out/2026-12-22/capture.png", "")
    assert "![](out/2026-12-22/capture.png)" in with_shot


def test_recent_structures_ignores_today_and_later(tmp_path):
    for d, st in [("2026-12-19", "리스트"), ("2026-12-20", "비교"), ("2026-12-22", "데모")]:
        (tmp_path / f"{d}.md").write_text(f"---\nstructure: {st}\n---\n", encoding="utf-8")
    assert script.recent_structures(tmp_path, date(2026, 12, 22), 2) == ["비교", "리스트"]
    assert script.recent_structures(tmp_path / "none", date(2026, 12, 22), 2) == []


def _setup(tmp_path, human=None):
    day = date(2026, 12, 22)
    note = note_path(tmp_path / "vault", day)
    note.parent.mkdir(parents=True)
    note.write_text(render_note(day, 1, score_items([make(raw_id="a")], NOW), "yt-a"), encoding="utf-8")
    (tmp_path / "vault" / "분석").mkdir()
    (tmp_path / "vault" / "분석" / "2026-12-22-yt-a.md").write_text(ANALYSIS, encoding="utf-8")
    if human:
        (tmp_path / "out" / "2026-12-22").mkdir(parents=True)
        (tmp_path / "out" / "2026-12-22" / "human_line.txt").write_text(human, encoding="utf-8")
    return day


def _ask(system, user):
    if "사실 확인" in system:
        return {"supported": True, "quote": "free for everyone starting today"}
    assert "확인된 사실:" in user
    return GOOD


def test_make_script_end_to_end(tmp_path):
    day = _setup(tmp_path)
    path = make_script(day, tmp_path, "k", "m", ask=_ask, fetch=lambda u: verify.page_text(PAGE),
                       cap=lambda url, out: out)
    text = path.read_text(encoding="utf-8")
    assert path.name == "2026-12-22.md" and "![](out/2026-12-22/capture.png)" in text


def test_make_script_stops_when_too_few_facts(tmp_path):
    day = _setup(tmp_path)
    no = lambda s, u: {"supported": False, "quote": ""}
    assert make_script(day, tmp_path, "k", "m", ask=no, fetch=lambda u: "", cap=lambda u, o: None) is None
    assert not (tmp_path / "scripts").exists()


def test_emphasis_marks_do_not_count_toward_card_length():
    card = "**" + "가" * 58 + "**"   # 표시 빼면 58자
    assert script.parse_script({**GOOD, "cards": [card] + GOOD["cards"][1:]}, "").cards[0] == card


def test_basis_says_official_only_for_official_sites():
    facts_official = [verify.Fact("a", "https://openai.com/index/x/", "q", "")]
    facts_blog = [verify.Fact("a", "https://www.adriankrebs.ch/hn-lab-sentiment/", "q", "")]
    assert script.basis_for(facts_official, "") == script.BASIS_DEMO
    assert script.basis_for(facts_blog, "") == script.BASIS_SOURCE
    assert script.basis_for(facts_blog, "써 봤어요") == script.BASIS_HUMAN
