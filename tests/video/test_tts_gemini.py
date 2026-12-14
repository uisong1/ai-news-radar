import base64
import io
import json
import urllib.error
import wave

import pytest

from radar.video import tts


def _payload(raw: bytes) -> dict:
    return {"candidates": [{"content": {"parts": [{"inlineData": {"data": base64.b64encode(raw).decode()}}]}}]}


def test_request_body_has_voice_style_and_audio_modality():
    body = tts.gemini_request_body("안녕", "Kore", "밝게")
    part = body["contents"][0]["parts"][0]
    assert part == {"text": "안녕", "speech_metadata": {"style": "밝게"}}
    assert body["generationConfig"]["responseModalities"] == ["AUDIO"]
    assert body["generationConfig"]["speechConfig"]["voiceConfig"]["voice"] == "Kore"


def test_request_body_without_style_has_no_metadata():
    assert "speech_metadata" not in tts.gemini_request_body("a", "Kore", "")["contents"][0]["parts"][0]


def test_decode_wraps_raw_pcm_as_wav():
    wav = tts.decode_gemini_response(_payload(b"\x00\x00" * 2400))
    with wave.open(io.BytesIO(wav)) as w:
        assert w.getframerate() == 24000 and w.getnframes() == 2400


def test_decode_keeps_riff_wav():
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(b"\x00\x00" * 10)
    assert tts.decode_gemini_response(_payload(buf.getvalue())) == buf.getvalue()


@pytest.mark.parametrize("payload", [{}, {"candidates": []}, {"candidates": [{"content": {"parts": [{}]}}]}, None])
def test_decode_missing_audio_raises(payload):
    with pytest.raises(tts.TTSError):
        tts.decode_gemini_response(payload)


class _Resp:
    def __init__(self, body): self.body = body
    def read(self): return json.dumps(self.body).encode()
    def __enter__(self): return self
    def __exit__(self, *a): return False


def test_post_json_retries_503_then_succeeds(monkeypatch):
    calls = []

    def fake(req, timeout):
        calls.append(1)
        if len(calls) == 1:
            raise urllib.error.HTTPError(req.full_url, 503, "busy", {}, None)
        return _Resp({"ok": 1})

    monkeypatch.setattr(tts.urllib.request, "urlopen", fake)
    assert tts._post_json("https://x", {}, {}, sleep=lambda s: None) == {"ok": 1}
    assert len(calls) == 2


def test_post_json_400_fails_without_retry(monkeypatch):
    calls = []

    def fake(req, timeout):
        calls.append(1)
        raise urllib.error.HTTPError(req.full_url, 400, "bad", {}, None)

    monkeypatch.setattr(tts.urllib.request, "urlopen", fake)
    with pytest.raises(tts.TTSError):
        tts._post_json("https://x", {}, {}, sleep=lambda s: None)
    assert len(calls) == 1


def test_provider_default_is_gemini_and_needs_key(monkeypatch):
    monkeypatch.delenv("RADAR_TTS", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(tts.TTSError):
        tts.provider_from_env()
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    assert tts.provider_from_env() == "gemini"


def test_synthesize_gemini_writes_wav(monkeypatch, tmp_path):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    seen = {}

    def fake(req, timeout):
        seen["url"] = req.full_url
        seen["key"] = req.get_header("X-goog-api-key")
        return _Resp(_payload(b"\x00\x00" * 24000))

    monkeypatch.setattr(tts.urllib.request, "urlopen", fake)
    secs = tts.synthesize("안녕", tmp_path / "a.wav", "gemini")
    assert secs == pytest.approx(1.0)
    assert "gemini-3.8-flash-tts:generateContent" in seen["url"] and seen["key"] == "k"


def test_voices_styles_mode_uses_orus_and_each_style(monkeypatch, tmp_path):
    from radar.video import voices
    calls = []

    def fake(text, path, voice=None):
        import os
        calls.append((voice, os.environ["RADAR_TTS_STYLE"]))
        path.write_bytes(b"x")

    monkeypatch.setattr(voices, "gemini_synthesize", fake)
    monkeypatch.delenv("RADAR_TTS_STYLE", raising=False)
    assert voices.main(["--styles", "--out", str(tmp_path)]) == 0
    assert [c[0] for c in calls] == ["Orus"] * 5
    assert [c[1] for c in calls] == [s for _, s in voices.STYLES]
    assert len(list((tmp_path / "styles-Orus").glob("*.wav"))) == 5
