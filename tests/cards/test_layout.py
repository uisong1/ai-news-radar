import pytest

from radar.cards.layout import (check_policy, fit_font_size, parse_script, pick_variant,
                                wrap_text)


def make_script(card5="(공식 데모 기준)", n=6, sources="출처: https://www.example.com/a"):
    blocks = []
    for i in range(1, n + 1):
        lines = [f"## 카드 {i}", f"문구 {i}"]
        if i == 5 and card5:
            lines.append(card5)
        lines.append(f"> 내레이션: 읽기 {i}.")
        blocks.append("\n".join(lines))
    front = '---\ndate: 2027-01-11\ntitle: "제목"\nbasis: 공식 데모 기준\n---\n\n'
    return front + "\n\n---\n\n".join(blocks) + "\n\n---\n\n" + sources + "\n"


def test_parse_script_reads_cards_meta_sources():
    s = parse_script(make_script())
    assert len(s.cards) == 6
    assert s.meta["title"] == "제목" and s.meta["basis"] == "공식 데모 기준"
    assert s.cards[0].text == "문구 1" and s.cards[0].narration == "읽기 1."
    assert s.cards[4].basis_note == "공식 데모 기준" and s.cards[4].image is None
    assert s.sources == ("https://www.example.com/a",)


def test_parse_script_image_line():
    s = parse_script(make_script(card5="![](out/2027-01-11/capture.png)"))
    assert s.cards[4].image == "out/2027-01-11/capture.png"


def test_parse_script_narration_defaults_to_text():
    s = parse_script("## 카드 1\n짧은 글\n\n---\n\n출처: https://x.example")
    assert s.cards[0].narration == "짧은 글"


@pytest.mark.parametrize("text", ["앞머리만", make_script(n=8), "## 카드 1\n> 내레이션: 말만"])
def test_parse_script_rejects(text):
    with pytest.raises(ValueError):
        parse_script(text)


def test_check_policy_ok_with_note_or_existing_image():
    assert check_policy(parse_script(make_script()), lambda p: False) == []
    img = parse_script(make_script(card5="![](cap.png)"))
    assert check_policy(img, lambda p: True) == []


def test_check_policy_blocks_missing_capture_note_or_sources():
    assert check_policy(parse_script(make_script(card5="")), lambda p: True)
    assert check_policy(parse_script(make_script(card5="![](cap.png)")), lambda p: False)
    assert check_policy(parse_script(make_script(sources="")), lambda p: True)


def char_measure(s):  # 한 글자 = 1
    return float(len(s))


def test_wrap_text_by_words_and_keeps_newlines():
    assert wrap_text("가나 다라 마바", 5, char_measure) == ["가나 다라", "마바"]
    assert wrap_text("가나\n다라", 10, char_measure) == ["가나", "다라"]


def test_wrap_text_splits_long_word():
    assert wrap_text("가나다라마바사", 3, char_measure) == ["가나다", "라마바", "사"]


def test_fit_font_size_shrinks_and_fails():
    def measure_for(size):
        return lambda s: len(s) * size

    size, lines = fit_font_size("가나다라", (400, 200), [100, 50], measure_for, 1.0)
    assert size == 100 and lines == ["가나다라"]
    size, _ = fit_font_size("가나다라마바사아자차카타", (400, 200), [100, 50], measure_for, 1.0)
    assert size == 50
    with pytest.raises(ValueError):
        fit_font_size("가" * 200, (400, 200), [100, 50], measure_for, 1.0)


def test_pick_variant_rotates():
    v = ("a", "b", "c")
    assert pick_variant(v, None) == "a"
    assert pick_variant(v, "a") == "b"
    assert pick_variant(v, "c") == "a"
    assert pick_variant(v, "zzz") == "a"
