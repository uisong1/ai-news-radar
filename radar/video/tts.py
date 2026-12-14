"""TTS 바깥 층. 제공자는 환경 변수 RADAR_TTS로 고른다.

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
import urllib.request
from pathlib import Path

from .audio import SAMPLE_RATE, wav_duration, write_silence

PROVIDERS = ("google", "say", "silent")
GOOGLE_URL = "https://texttospeech.googleapis.com/v1/text:synthesize"
DEFAULT_GOOGLE_VOICE = "ko-KR-Wavenet-A"
DEFAULT_SAY_VOICE = "Yuna"
SILENT_CHARS_PER_SEC = 7.0
TIMEOUT_SEC = 60


class TTSError(RuntimeError):
    pass


def provider_from_env() -> str:
    provider = os.environ.get("RADAR_TTS", "google").strip().lower()
    if provider not in PROVIDERS:
        raise TTSError(f"RADAR_TTS는 {', '.join(PROVIDERS)} 중 하나여야 함: {provider}")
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
    if provider == "google":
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
