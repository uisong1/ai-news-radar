"""ElevenLabs 목소리 비교용(아직 영상 엔진 제공자는 아님). 키는 ELEVENLABS_API_KEY.

    ELEVENLABS_API_KEY=... python -m radar.video.eleven [--out out/voices-11] [--n 6]

한국어 공유 목소리(voice library)를 n개 고르고, 같은 문장을 eleven_v3로 읽혀 mp3로 저장한다.
v3가 안 되면 eleven_multilingual_v2로 다시 시도한다.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .voices import SAMPLE_TEXT

API = "https://api.elevenlabs.io/v1"
MODELS = ("eleven_v3", "eleven_multilingual_v2")
TIMEOUT_SEC = 60


def _req(url: str, key: str, body: dict | None = None) -> bytes:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method="POST" if body is not None else "GET",
                                 headers={"xi-api-key": key, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as resp:
        return resp.read()


def pick_voices(payload: dict, n: int) -> list[tuple[str, str]]:
    """공유 목소리 응답 → (voice_id, 이름) n개. 남녀를 번갈아 고른다."""
    voices = payload.get("voices") if isinstance(payload, dict) else None
    if not isinstance(voices, list):
        return []
    rows = [v for v in voices if isinstance(v, dict) and isinstance(v.get("voice_id"), str)]
    male = [v for v in rows if v.get("gender") == "male"]
    female = [v for v in rows if v.get("gender") == "female"]
    other = [v for v in rows if v not in male and v not in female]
    mixed = [v for pair in zip(female, male) for v in pair] + female[len(male):] + male[len(female):] + other
    return [(v["voice_id"], str(v.get("name") or v["voice_id"])) for v in mixed[:n]]


def safe_name(name: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in name)[:40]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="ElevenLabs 한국어 목소리 비교용 mp3 만들기")
    ap.add_argument("--out", default="out/voices-11")
    ap.add_argument("--n", type=int, default=6)
    ap.add_argument("--text", default=SAMPLE_TEXT)
    args = ap.parse_args(argv)
    key = os.environ.get("ELEVENLABS_API_KEY", "")
    if not key:
        print("[오류] ELEVENLABS_API_KEY가 없음", file=sys.stderr)
        return 2
    query = urllib.parse.urlencode({"language": "ko", "page_size": 30})
    try:
        voices = pick_voices(json.loads(_req(f"{API}/shared-voices?{query}", key)), args.n)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        print(f"[오류] 목소리 목록 실패: HTTP {exc.code} {detail}", file=sys.stderr)
        if exc.code == 401:
            print("  → 키가 틀렸거나, 키 권한에 Voices(읽기)·Text to Speech가 꺼져 있음", file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(f"[오류] 목소리 목록 실패: {exc}", file=sys.stderr)
        return 1
    if not voices:
        print("[오류] 한국어 목소리를 못 찾음", file=sys.stderr)
        return 1
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    failed = 0
    for i, (vid, name) in enumerate(voices):
        path = out / f"{i + 1}-{safe_name(name)}.mp3"
        for model in MODELS:
            try:
                audio = _req(f"{API}/text-to-speech/{vid}", key, {"text": args.text, "model_id": model})
                path.write_bytes(audio)
                print(f"[완료] {path} ({model})")
                break
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", "replace")[:200]
                print(f"[재시도] {name} {model}: HTTP {exc.code} {detail}", file=sys.stderr)
            except OSError as exc:
                print(f"[재시도] {name} {model}: {exc}", file=sys.stderr)
        else:
            failed += 1
    return 1 if failed == len(voices) else 0


if __name__ == "__main__":
    raise SystemExit(main())
