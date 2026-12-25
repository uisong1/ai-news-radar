import base64

import pytest

from radar.cards.layout import parse_script
from radar.video import tts
from radar.video.audio import concat_wavs, wav_duration, write_silence
from radar.video.ffmpeg_cmd import concat_list, video_cmd
from radar.video.package import (PLATFORMS, X_MAX_WEIGHT, build_captions, render_captions,
                                 trim_to_weight, x_weight)
from tests.cards.test_layout import make_script


def test_build_captions_has_all_platforms_sources_and_tts_note():
    caps = build_captions(parse_script(make_script()))
    assert set(caps) == set(PLATFORMS)
    assert "출처: https://www.example.com/a" in caps["YouTube"]
    assert "AI 음성(TTS)" in caps["YouTube"] and "(공식 데모 기준)" in caps["인스타"]
    assert "https://" not in caps["X"] and x_weight(caps["X"]) <= X_MAX_WEIGHT
    text = render_captions(caps)
    assert [ln for ln in text.splitlines() if ln.startswith("## ")] == [f"## {p}" for p in PLATFORMS]


def test_x_weight_and_trim():
    assert x_weight("ab가") == 4
    out = trim_to_weight("가" * 200, 280)
    assert out.endswith("…") and x_weight(out) <= 280


def test_concat_list_repeats_last_and_rejects_bad_names():
    text = concat_list(["a.png", "b.png"], [1.0, 2.5])
    assert text.splitlines() == ["file 'a.png'", "duration 1.000", "file 'b.png'",
                                 "duration 2.500", "file 'b.png'"]
    with pytest.raises(ValueError):
        concat_list(["a'.png"], [1.0])
    with pytest.raises(ValueError):
        concat_list(["a.png"], [])


def test_video_cmd_has_subtitles_and_output():
    cmd = video_cmd("cards.txt", "n.wav", "s.srt", "/fonts", "v.mp4")
    assert cmd[0] == "ffmpeg" and cmd[-1] == "v.mp4"
    vf = cmd[cmd.index("-vf") + 1]
    assert "subtitles=s.srt:fontsdir=/fonts" in vf
    assert "subtitles" not in video_cmd("c", "n", None, "/f", "o")[cmd.index("-vf") + 1]


def test_wav_concat_and_duration(tmp_path):
    a, b = tmp_path / "a.wav", tmp_path / "b.wav"
    write_silence(a, 1.0)
    write_silence(b, 0.5)
    total = concat_wavs([a, b], 0.25, tmp_path / "out.wav")
    assert total == pytest.approx(2.0, abs=0.01)
    assert wav_duration(a) == pytest.approx(1.0)


def test_tts_provider_env(monkeypatch):
    monkeypatch.setenv("RADAR_TTS", "google")
    monkeypatch.delenv("GOOGLE_TTS_API_KEY", raising=False)
    with pytest.raises(tts.TTSError, match="GOOGLE_TTS_API_KEY"):
        tts.provider_from_env()
    monkeypatch.setenv("RADAR_TTS", "nope")
    with pytest.raises(tts.TTSError):
        tts.provider_from_env()
    monkeypatch.setenv("RADAR_TTS", "silent")
    assert tts.provider_from_env() == "silent"


def test_google_body_and_response_checks():
    body = tts.google_request_body("안녕", "ko-KR-Wavenet-A")
    assert body["voice"]["languageCode"] == "ko-KR"
    assert body["audioConfig"]["audioEncoding"] == "LINEAR16"
    assert tts.decode_google_response({"audioContent": base64.b64encode(b"xy").decode()}) == b"xy"
    for bad in ({}, {"audioContent": 3}, None):
        with pytest.raises(tts.TTSError):
            tts.decode_google_response(bad)


def test_google_synthesize_mocked(monkeypatch, tmp_path):
    src = tmp_path / "src.wav"
    write_silence(src, 0.5)
    payload = ('{"audioContent": "%s"}' % base64.b64encode(src.read_bytes()).decode()).encode()

    class FakeResp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return payload

    monkeypatch.setenv("GOOGLE_TTS_API_KEY", "test-key")
    monkeypatch.setattr(tts.urllib.request, "urlopen", lambda req, timeout: FakeResp())
    secs = tts.synthesize("안녕", tmp_path / "out.wav", "google")
    assert secs == pytest.approx(0.5, abs=0.01)


def test_silent_provider_estimates_length(tmp_path):
    secs = tts.synthesize("가" * 70, tmp_path / "s.wav", "silent")
    assert secs == pytest.approx(10.0, abs=0.01)


def test_write_captions_keeps_human_edits_but_refreshes_untouched(tmp_path):
    from radar.video.package import write_captions
    assert write_captions(tmp_path, "v1").name == "captions.md"
    assert write_captions(tmp_path, "v2").name == "captions.md"          # 사람이 안 고침 → 새 내용
    assert (tmp_path / "captions.md").read_text(encoding="utf-8") == "v2"
    (tmp_path / "captions.md").write_text("사람이 고침", encoding="utf-8")
    assert write_captions(tmp_path, "v3").name == "captions.draft.md"
    assert (tmp_path / "captions.md").read_text(encoding="utf-8") == "사람이 고침"
