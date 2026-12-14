from radar.motion.build import _cues, _map_word_times, render_cmd


def test_map_word_times_same_count_only():
    assert _map_word_times("AI 좋다", [("에이아이", 0, 1), ("좋다", 1, 2)]) == [("AI", 0, 1), ("좋다", 1, 2)]
    assert _map_word_times("AI 좋다", [("하나", 0, 1)]) is None
    assert _map_word_times("AI", None) is None


def test_cues_group_words():
    words = [{"text": t, "startMs": i * 500, "endMs": i * 500 + 400} for i, t in enumerate(["회의록,", "아직도", "손으로", "쓰세요?"])]
    cues = _cues(words)
    assert cues[-1].text.endswith("쓰세요?") and cues[0].start == 0


def test_render_cmd(tmp_path):
    cmd = render_cmd(tmp_path / "p.json", tmp_path / "o.mp4", "/chrome")
    assert cmd[:4] == ["npx", "remotion", "render", "src/index.ts"]
    assert f"--props={tmp_path / 'p.json'}" in cmd and "--browser-executable=/chrome" in cmd
    assert not any(c.startswith("--browser") for c in render_cmd(tmp_path / "p", tmp_path / "o", None))
