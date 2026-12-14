import pytest

from radar.cards.layout import Card, parse_script, split_marks, strip_marks
from radar.motion.props import build_props, estimate_word_times, png_size, short_url, source_line
from radar.motion.scenes import choose_scene, find_compare, find_number, list_items
from radar.video import tts


def card(text, n=2, **kw):
    return Card(n, text, text, **kw)


def test_marks():
    assert strip_marks("a **b** c") == "a b c"
    assert split_marks("x**강조**y") == [("x", False), ("강조", True), ("y", False)]


def test_parse_script_reads_scene_hint_box_and_strips_marks_from_narration():
    s = parse_script("## 카드 1\n**큰** 글\n> 장면: Number\n> 강조: 0.1,0.2,0.3,0.4\n\n---\n\n출처: https://x.example")
    c = s.cards[0]
    assert c.scene == "number" and c.box == (0.1, 0.2, 0.3, 0.4)
    assert c.text == "**큰** 글" and c.narration == "큰 글"
    bad = parse_script("## 카드 1\n글\n> 강조: 0.1,0.2,3,0.4\n\n---\n\n출처: https://x.example")
    assert bad.cards[0].box is None


@pytest.mark.parametrize("text,expect", [
    ("무료로 한 달 **300분**까지", (300.0, "", "분")),
    ("월 $20이면 충분", (20.0, "$", "")),
    ("속도가 2.5배 빨라짐", (2.5, "", "배")),
])
def test_find_number(text, expect):
    n = find_number(text)
    assert (n.value, n.prefix, n.suffix) == expect


@pytest.mark.parametrize("text", ["GPT-4.1 출시", "3분 만에 5개 만들기", "숫자 없음", "가" * 40 + " 3분"])
def test_find_number_none(text):
    assert find_number(text) is None


def test_compare_and_list():
    assert find_compare("엑셀 수식 vs AI 자동") == ("엑셀 수식", "AI 자동")
    assert find_compare("그냥 글") is None
    assert list_items("제목\n하나\n둘") == ("제목", ["하나", "둘"])
    assert list_items("한 줄\n두 줄") is None


def test_choose_scene_rules_and_hints():
    assert choose_scene(card("아무 글"), 0, 6, False) == "hook"
    assert choose_scene(card("아무 글"), 5, 6, False) == "outro"
    assert choose_scene(card("아무 글"), 2, 6, True) == "screen"
    assert choose_scene(card("한 달 300분"), 2, 6, False) == "number"
    assert choose_scene(card("아무 글"), 2, 6, False) == "text"
    assert choose_scene(card("아무 글", scene="screen"), 2, 6, False) == "text"  # 캡처 없으면 무시
    assert choose_scene(card("제목\n가\n나", scene="list"), 0, 6, False) == "list"


def test_estimate_word_times():
    t = estimate_word_times("가나 다라마바", 3.0)
    assert t[0] == ("가나", 0.0, 1.0) and t[-1][2] == pytest.approx(3.0)
    assert estimate_word_times("", 1) == []


def test_png_size_and_urls():
    head = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + (1280).to_bytes(4, "big") + (960).to_bytes(4, "big")
    assert png_size(head) == (1280, 960)
    assert png_size(b"GIF89a" + b"0" * 30) is None
    assert short_url("https://www.example.com/a/b") == "example.com/a/b"
    assert source_line(("https://www.example.com/x",), "공식 데모 기준") == "출처: example.com · 공식 데모 기준"


SCRIPT = """---
title: "도구"
basis: 공식 데모 기준
---

## 카드 1
**회의록** 끝
> 내레이션: 회의록 끝.

---

## 카드 2
한 달 300분
> 내레이션: 한 달 삼백분.

---

## 카드 3
화면
![](cap.png)
> 강조: 0.1,0.5,0.2,0.1
> 내레이션: 화면을 보면.

---

출처: https://www.example.com/p
"""


def test_build_props_timeline_scenes_words():
    s = parse_script(SCRIPT)
    props = build_props(s, [1.0, 2.0, 1.5], [None, None, [("화면을", 0.0, 0.5), ("보면.", 0.5, 1.5)]],
                        lambda c: ("_run/c.png", (1000, 500)) if c.image else None, "_run/n.wav")
    types = [sc["type"] for sc in props["scenes"]]
    assert types == ["hook", "number", "outro"]  # 마지막 카드는 캡처가 있어도 마무리
    first, second = props["scenes"][0], props["scenes"][1]
    assert first["from"] == 0 and second["from"] == first["duration"]
    assert props["durationInFrames"] == props["scenes"][-1]["from"] + props["scenes"][-1]["duration"]
    assert props["words"][0] == {"text": "회의록", "startMs": 0, "endMs": props["words"][0]["endMs"], "em": True}
    last = props["words"][-1]
    assert last["text"] == "보면." and last["endMs"] - last["startMs"] == 1000
    assert props["source"] == "출처: example.com · 공식 데모 기준" and props["accent"].startswith("#")


def test_build_props_screen_box_converted_to_width_units():
    text = SCRIPT.replace("## 카드 3", "## 카드 3\n> 장면: screen").replace("출처:", "---\n\n## 카드 4\n끝\n\n---\n\n출처:")
    s = parse_script(text)
    props = build_props(s, [1, 1, 1, 1], [None] * 4,
                        lambda c: ("_run/c.png", (1000, 500)) if c.image else None, None)
    screen = props["scenes"][2]
    assert screen["type"] == "screen" and screen["aspect"] == 0.5
    assert screen["box"] == {"x": 0.1, "y": 0.25, "w": 0.2, "h": 0.05}


def test_build_props_rejects_count_mismatch():
    with pytest.raises(ValueError):
        build_props(parse_script(SCRIPT), [1.0], [None], lambda c: None, None)


def test_ssml_marks_and_timepoints():
    ssml = tts.ssml_with_marks(["A&B", "끝"])
    assert ssml == '<speak><mark name="0"/>A&amp;B <mark name="1"/>끝<mark name="end"/></speak>'
    payload = {"timepoints": [{"markName": "0", "timeSeconds": 0.0}, {"markName": "1", "timeSeconds": 0.4},
                              {"markName": "end", "timeSeconds": 0.9}]}
    assert tts.word_times_from_timepoints(["A", "B"], payload) == [("A", 0.0, 0.4), ("B", 0.4, 0.9)]
    assert tts.word_times_from_timepoints(["A", "B"], {"timepoints": payload["timepoints"][:2]}) is None
    assert tts.word_times_from_timepoints(["A"], {}) is None
