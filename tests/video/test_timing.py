import pytest

from radar.video.timing import (Cue, apply_pronunciation, build_timeline, card_cues,
                                length_warning, parse_pronunciation, split_caption,
                                split_sentences, to_srt)


def test_split_sentences_keeps_decimals_and_abbrev():
    assert split_sentences("GPT-4.1이 나왔어요. 정말요? 네!") == ["GPT-4.1이 나왔어요.", "정말요?", "네!"]
    assert split_sentences("예를 들면 e.g. 이런 것. 끝.") == ["예를 들면 e.g. 이런 것.", "끝."]
    assert split_sentences("  ") == []


def test_pronunciation_parse_and_apply_only_whole_words():
    rules = parse_pronunciation("# 주석\nAI → 에이아이\nLLM = 엘엘엠\n잘못된 줄")
    assert rules == {"AI": "에이아이", "LLM": "엘엘엠"}
    assert apply_pronunciation("AI와 LLM, OpenAI", rules) == "에이아이와 엘엘엠, OpenAI"


def test_build_timeline_adds_pad():
    segs = build_timeline([2.0, 3.0], pad=0.5)
    assert [(s.card, s.start, s.end) for s in segs] == [(1, 0.0, 2.5), (2, 2.5, 6.0)]
    with pytest.raises(ValueError):
        build_timeline([1.0, 0.0])


def test_length_warning():
    assert length_warning(35) is None
    assert "짧음" in length_warning(24.8)
    assert "김" in length_warning(45)


def test_split_caption():
    assert split_caption("가나다 라마바 사아자", 7) == ["가나다 라마바", "사아자"]
    assert split_caption("가나다라마바사아", 3) == ["가나다", "라마바", "사아"]


def test_card_cues_spread_by_chars():
    cues = card_cues("가나. 다라마바.", start=10.0, speech_secs=3.0)
    assert [c.text for c in cues] == ["가나.", "다라마바."]
    assert cues[0].start == 10.0 and cues[-1].end == pytest.approx(13.0)
    assert card_cues("", 0, 1) == []


def test_to_srt_format():
    srt = to_srt([Cue(0, 1.25, "하나"), Cue(61.5, 3723.004, "둘")])
    assert srt.startswith("1\n00:00:00,000 --> 00:00:01,250\n하나\n")
    assert "2\n00:01:01,500 --> 01:02:03,004\n둘\n" in srt
