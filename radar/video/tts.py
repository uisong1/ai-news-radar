"""TTS 바깥 층. 제공자는 환경 변수 RADAR_TTS로 고른다.

- gemini(기본): Gemini API TTS(gemini-3.8-flash-tts), 키는 GEMINI_API_KEY. 가장 사람 같고
  말투 지시(RADAR_TTS_STYLE)가 된다. 단어 시각은 안 줘서 글자 수로 추정. docs/plans/tts-voice.plan.md
- elevenlabs: ElevenLabs(eleven_v3), 키 ELEVENLABS_API_KEY, 목소리 ID는 RADAR_TTS_VOICE(필수).
  나중에 바꿀 수 있게 준비만 해 둔 것(2026-12-14 사용자). 유료 플랜(Starter 월 $6)부터 API 사용.
- google: Google Cloud Text-to-Speech REST, 키는 GOOGLE_TTS_API_KEY.
  2026-12 기준 WaveNet 월 400만 자·Chirp 3 HD 월 100만 자 무료(가격표 확인), 우리 사용량은 월 1만 자 안팎.
- say: 맥 내장 `say`(무료). 상업 이용 조건은 확인 필요라 시험용.
- silent: 무음(글자 수로 길이 추정). 화면·타이밍 미리보기 전용, 게시 금지.
"""

from __future__ import annotations

import base64
import json
import os
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path

from .audio import SAMPLE_RATE, wav_duration, write_silence

PROVIDERS = ("gemini", "elevenlabs", "google", "say", "silent")
ELEVEN_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=pcm_24000"
DEFAULT_ELEVEN_MODEL = "eleven_v3"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DEFAULT_GEMINI_MODEL = "gemini-3.8-flash-tts"
DEFAULT_GEMINI_VOICE = "Orus"  # 2026-12-14 사용자 선택(후보 6번)
# 2026-12-14: "신나게·밝게" 지시가 광고 성우처럼 AI 티가 나서 과장 없는 "자연" 말투로 바꿈(voices.STYLES 1번).
DEFAULT_GEMINI_STYLE = ("한국어로, 대본 읽는 티 없이 실제 사람이 편하게 말하듯. 과장하지 말고 억양은 자연스럽게, "
                        "보통 속도로, 문장 사이에 살짝 숨 쉬듯 쉬면서.")
RETRY_CODES = (429, 500, 503)
RETRIES = 2
GOOGLE_URL = "https://texttospeech.googleapis.com/v1/text:synthesize"
DEFAULT_GOOGLE_VOICE = "ko-KR-Wavenet-A"
DEFAULT_SAY_VOICE = "Yuna"
SILENT_CHARS_PER_SEC = 7.0
TIMEOUT_SEC = 60


class TTSError(RuntimeError):
    pass


def provider_from_env() -> str:
    provider = os.environ.get("RADAR_TTS", "gemini").strip().lower()
    if provider not in PROVIDERS:
        raise TTSError(f"RADAR_TTS는 {', '.join(PROVIDERS)} 중 하나여야 함: {provider}")
    if provider == "gemini" and not os.environ.get("GEMINI_API_KEY"):
        raise TTSError("GEMINI_API_KEY가 없음. 키를 넣거나, 미리보기만 하려면 RADAR_TTS=silent")
    if provider == "elevenlabs" and not (os.environ.get("ELEVENLABS_API_KEY")
                                         and os.environ.get("RADAR_TTS_VOICE")):
        raise TTSError("elevenlabs는 ELEVENLABS_API_KEY와 RADAR_TTS_VOICE(목소리 ID)가 필요함")
    if provider == "google" and not os.environ.get("GOOGLE_TTS_API_KEY"):
        raise TTSError("GOOGLE_TTS_API_KEY가 없음. 키를 넣거나, 미리보기만 하려면 RADAR_TTS=silent")
    return provider


def google_request_body(text: str, voice: str, rate: float = 1.1) -> dict:
    return {
        "input": {"text": text},
        "voice": {"languageCode": "ko-KR", "name": voice},
        "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": SAMPLE_RATE,
                        "speakingRate": rate},
    }


def decode_google_response(payload: dict) -> bytes:
    content = payload.get("audioContent") if isinstance(payload, dict) else None
    if not isinstance(content, str) or not content:
        raise TTSError("TTS 응답에 audioContent가 없음")
    return base64.b64decode(content)


def _google(text: str, out: Path) -> None:
    body = google_request_body(text, os.environ.get("RADAR_TTS_VOICE", DEFAULT_GOOGLE_VOICE))
    req = urllib.request.Request(
        GOOGLE_URL, data=json.dumps(body).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json",
                 "X-Goog-Api-Key": os.environ["GOOGLE_TTS_API_KEY"]})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except (OSError, ValueError) as exc:
        raise TTSError(f"Google TTS 호출 실패: {exc}") from exc
    out.write_bytes(decode_google_response(payload))


def gemini_request_body(text: str, voice: str, style: str) -> dict:
    part: dict = {"text": text}
    if style:
        part["speech_metadata"] = {"style": style}
    return {
        "contents": [{"role": "user", "parts": [part]}],
        "generationConfig": {"responseModalities": ["AUDIO"],
                             "speechConfig": {"voiceConfig": {"voice": voice}}},
    }


def decode_gemini_response(payload: dict) -> bytes:
    """응답의 base64 오디오 → WAV 바이트. 머리 없는 PCM(24kHz 모노 16bit)이면 WAV로 감싼다."""
    try:
        data = payload["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]
    except (KeyError, IndexError, TypeError) as exc:
        raise TTSError("Gemini TTS 응답에 오디오가 없음") from exc
    if not isinstance(data, str) or not data:
        raise TTSError("Gemini TTS 오디오가 비어 있음")
    raw = base64.b64decode(data)
    if raw[:4] == b"RIFF":
        return raw
    return pcm_to_wav(raw)


def _post_json(url: str, body: dict, headers: dict, sleep=time.sleep) -> dict:
    """POST, 429·5xx는 RETRIES번 다시 시도."""
    for attempt in range(RETRIES + 1):
        req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), method="POST",
                                     headers={"Content-Type": "application/json", **headers})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code in RETRY_CODES and attempt < RETRIES:
                sleep(2 * (attempt + 1))
                continue
            raise TTSError(f"TTS 호출 실패: HTTP {exc.code}") from exc
        except (OSError, ValueError) as exc:
            raise TTSError(f"TTS 호출 실패: {exc}") from exc
    raise TTSError("TTS 호출 실패")


def gemini_synthesize(text: str, out: Path, voice: str | None = None) -> None:
    model = os.environ.get("RADAR_TTS_MODEL", DEFAULT_GEMINI_MODEL)
    body = gemini_request_body(
        text, voice or os.environ.get("RADAR_TTS_VOICE", DEFAULT_GEMINI_VOICE),
        os.environ.get("RADAR_TTS_STYLE", DEFAULT_GEMINI_STYLE))
    payload = _post_json(GEMINI_URL.format(model=model), body,
                         {"x-goog-api-key": os.environ.get("GEMINI_API_KEY", "")})
    out.write_bytes(decode_gemini_response(payload))


def pcm_to_wav(raw: bytes, rate: int = SAMPLE_RATE) -> bytes:
    import io

    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(raw)
    return buf.getvalue()


def eleven_request_body(text: str, model: str) -> dict:
    return {"text": text, "model_id": model, "language_code": "ko"}


def _post_audio(url: str, body: dict, headers: dict) -> bytes:
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as resp:
            return resp.read()
    except urllib.error.HTTPError as exc:
        raise TTSError(f"TTS 호출 실패: HTTP {exc.code}") from exc
    except OSError as exc:
        raise TTSError(f"TTS 호출 실패: {exc}") from exc


def eleven_synthesize(text: str, out: Path) -> None:
    """ElevenLabs → 24kHz PCM → WAV. 단어 시각은 아직 안 씀(글자 수 추정)."""
    voice = os.environ.get("RADAR_TTS_VOICE", "")
    if not voice:
        raise TTSError("RADAR_TTS_VOICE(ElevenLabs 목소리 ID)가 없음")
    raw = _post_audio(ELEVEN_URL.format(voice=voice),
                      eleven_request_body(text, os.environ.get("RADAR_TTS_MODEL", DEFAULT_ELEVEN_MODEL)),
                      {"xi-api-key": os.environ.get("ELEVENLABS_API_KEY", "")})
    if not raw:
        raise TTSError("ElevenLabs 응답 오디오가 비어 있음")
    out.write_bytes(pcm_to_wav(raw))


def _say(text: str, out: Path) -> None:
    voice = os.environ.get("RADAR_TTS_VOICE", DEFAULT_SAY_VOICE)
    with tempfile.TemporaryDirectory() as tmp:
        aiff = Path(tmp) / "say.aiff"
        try:
            subprocess.run(["say", "-v", voice, "-o", str(aiff), text], check=True)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(aiff),
                            "-ac", "1", "-ar", str(SAMPLE_RATE), str(out)], check=True)
        except (OSError, subprocess.CalledProcessError) as exc:
            raise TTSError(f"say 실패: {exc}") from exc


def synthesize(text: str, out: Path, provider: str) -> float:
    """text를 읽은 WAV를 out에 쓰고 길이(초)를 돌려준다."""
    if provider == "gemini":
        gemini_synthesize(text, out)
    elif provider == "elevenlabs":
        eleven_synthesize(text, out)
    elif provider == "google":
        _google(text, out)
    elif provider == "say":
        _say(text, out)
    elif provider == "silent":
        write_silence(out, max(1.0, len(text.replace(" ", "")) / SILENT_CHARS_PER_SEC))
    else:
        raise TTSError(f"모르는 TTS 제공자: {provider}")
    return wav_duration(out)


# ---------- 단어 시각 (영상 v2 단어 자막용) ----------

GOOGLE_BETA_URL = "https://texttospeech.googleapis.com/v1beta1/text:synthesize"
WordTimes = list[tuple[str, float, float]]


def ssml_with_marks(words: list[str]) -> str:
    """단어마다 앞에 <mark name="i"/>, 끝에 <mark name="end"/>."""
    from xml.sax.saxutils import escape

    body = " ".join(f'<mark name="{i}"/>{escape(w)}' for i, w in enumerate(words))
    return f'<speak>{body}<mark name="end"/></speak>'


def word_times_from_timepoints(words: list[str], payload: dict) -> WordTimes | None:
    """응답 timepoints → (단어, 시작, 끝). 빠진 표시가 있으면 None(글자 수 비율로 대신)."""
    points = payload.get("timepoints") if isinstance(payload, dict) else None
    if not isinstance(points, list):
        return None
    at = {}
    for p in points:
        if isinstance(p, dict) and isinstance(p.get("timeSeconds"), (int, float)):
            at[str(p.get("markName"))] = float(p["timeSeconds"])
    names = [str(i) for i in range(len(words))] + ["end"]
    if any(n not in at for n in names):
        return None
    return [(w, round(at[names[i]], 3), round(at[names[i + 1]], 3)) for i, w in enumerate(words)]


def _google_words(text: str, out: Path) -> WordTimes | None:
    words = text.split()
    body = google_request_body(text, os.environ.get("RADAR_TTS_VOICE", DEFAULT_GOOGLE_VOICE))
    body["input"] = {"ssml": ssml_with_marks(words)}
    body["enableTimePointing"] = ["SSML_MARK"]
    req = urllib.request.Request(
        GOOGLE_BETA_URL, data=json.dumps(body).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json",
                 "X-Goog-Api-Key": os.environ["GOOGLE_TTS_API_KEY"]})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except (OSError, ValueError) as exc:
        raise TTSError(f"Google TTS 호출 실패: {exc}") from exc
    out.write_bytes(decode_google_response(payload))
    return word_times_from_timepoints(words, payload)


def synthesize_words(text: str, out: Path, provider: str) -> tuple[float, WordTimes | None]:
    """음성 + (가능하면) 단어 시각. google만 단어 시각을 준다."""
    if provider == "google":
        times = _google_words(text, out)
        return wav_duration(out), times
    return synthesize(text, out, provider), None
