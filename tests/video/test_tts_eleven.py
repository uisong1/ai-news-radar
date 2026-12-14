import io
import wave

import pytest

from radar.video import tts


class _Resp:
    def __init__(self, body): self.body = body
    def read(self): return self.body
    def __enter__(self): return self
    def __exit__(self, *a): return False


def test_eleven_needs_key_and_voice(monkeypatch):
    monkeypatch.setenv("RADAR_TTS", "elevenlabs")
    monkeypatch.setenv("ELEVENLABS_API_KEY", "sk_x")
    monkeypatch.delenv("RADAR_TTS_VOICE", raising=False)
    with pytest.raises(tts.TTSError):
        tts.provider_from_env()
    monkeypatch.setenv("RADAR_TTS_VOICE", "v1")
    assert tts.provider_from_env() == "elevenlabs"


def test_eleven_synthesize_wraps_pcm(monkeypatch, tmp_path):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "sk_x")
    monkeypatch.setenv("RADAR_TTS_VOICE", "voiceABC")
    monkeypatch.delenv("RADAR_TTS_MODEL", raising=False)
    seen = {}

    def fake(req, timeout):
        seen["url"] = req.full_url
        seen["key"] = req.get_header("Xi-api-key")
        seen["body"] = req.data
        return _Resp(b"\x00\x00" * 12000)

    monkeypatch.setattr(tts.urllib.request, "urlopen", fake)
    secs = tts.synthesize("안녕", tmp_path / "a.wav", "elevenlabs")
    assert secs == pytest.approx(0.5)
    assert "/text-to-speech/voiceABC?output_format=pcm_24000" in seen["url"]
    assert seen["key"] == "sk_x" and b"eleven_v3" in seen["body"]
    with wave.open(str(tmp_path / "a.wav")) as w:
        assert w.getframerate() == 24000


def test_eleven_empty_audio_raises(monkeypatch, tmp_path):
    monkeypatch.setenv("RADAR_TTS_VOICE", "v")
    monkeypatch.setattr(tts.urllib.request, "urlopen", lambda req, timeout: _Resp(b""))
    with pytest.raises(tts.TTSError):
        tts.eleven_synthesize("a", tmp_path / "a.wav")
