"""목소리 고르기: 같은 문장을 후보 목소리로 뽑아 out/voices/에 저장한다.

    GEMINI_API_KEY=... python -m radar.video.voices [--out out/voices] [--voices Kore,Puck,...]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .tts import TTSError, gemini_synthesize

SAMPLE_TEXT = ("회의록, 아직도 손으로 쓰세요? 이 도구는 회의가 끝나고 1분 만에 요약을 만들어 줘요. "
               "무료로 한 달 300분까지 쓸 수 있어요.")
# 여성 3 + 남성 3 (문서 설명 기준). 고른 뒤 RADAR_TTS_VOICE로 고정.
CANDIDATES = ("Kore", "Aoede", "Leda", "Puck", "Charon", "Orus")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Gemini TTS 목소리 비교용 wav 만들기")
    ap.add_argument("--out", default="out/voices")
    ap.add_argument("--voices", default=",".join(CANDIDATES))
    ap.add_argument("--text", default=SAMPLE_TEXT)
    args = ap.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    failed = 0
    for i, voice in enumerate(v.strip() for v in args.voices.split(",") if v.strip()):
        path = out / f"{i + 1}-{voice}.wav"
        try:
            gemini_synthesize(args.text, path, voice=voice)
            print(f"[완료] {path}")
        except TTSError as exc:
            failed += 1
            print(f"[실패] {voice}: {exc}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
