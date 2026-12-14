"""목소리 고르기: 같은 문장을 후보 목소리로 뽑아 out/voices/에 저장한다.

    GEMINI_API_KEY=... python -m radar.video.voices [--out out/voices] [--voices Kore,Puck,...]
    GEMINI_API_KEY=... python -m radar.video.voices --styles [--voices Orus]   # 말투 비교
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import os

from .tts import TTSError, gemini_synthesize

SAMPLE_TEXT = ("회의록, 아직도 손으로 쓰세요? 이 도구는 회의가 끝나고 1분 만에 요약을 만들어 줘요. "
               "무료로 한 달 300분까지 쓸 수 있어요.")
# 여성 3 + 남성 3 (문서 설명 기준). 고른 뒤 RADAR_TTS_VOICE로 고정.
CANDIDATES = ("Kore", "Aoede", "Leda", "Puck", "Charon", "Orus")
# 말투 후보(이름, 지시). 고른 뒤 RADAR_TTS_STYLE 기본값으로.
STYLES = (
    ("자연", "한국어로, 대본 읽는 티 없이 실제 사람이 편하게 말하듯. 과장하지 말고 억양은 자연스럽게, "
            "보통 속도로, 문장 사이에 살짝 숨 쉬듯 쉬면서."),
    ("차분", "한국어로, 20대 남자가 혼잣말하듯 차분하고 낮게. 또박또박 읽지 말고 자연스럽게 말끝을 흐려도 됨."),
    ("뉴스", "한국어로, 라디오 아침 뉴스 진행자처럼 또렷하고 신뢰감 있게. 너무 빠르지 않게."),
    ("친구", "한국어로, 카톡 음성 메시지로 친구한테 '야 이거 봐' 하고 신기한 걸 알려 주듯. 반말 느낌의 가벼운 톤, 중간중간 숨 쉬고 웃음기 있게."),
    ("유튜버", "한국어로, 테크 유튜버가 쇼츠 첫 3초에 시선 끌듯 에너지 높고 빠르게. 강조어에 힘을 줌."),
)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Gemini TTS 목소리 비교용 wav 만들기")
    ap.add_argument("--out", default="out/voices")
    ap.add_argument("--voices", default=",".join(CANDIDATES))
    ap.add_argument("--text", default=SAMPLE_TEXT)
    ap.add_argument("--styles", action="store_true", help="목소리 하나로 말투 4가지 비교")
    args = ap.parse_args(argv)
    out = Path(args.out)
    if args.styles:
        voice = args.voices.split(",")[0].strip() if args.voices != ",".join(CANDIDATES) else "Orus"
        return _styles(args.text, voice, out / f"styles-{voice}")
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


def _styles(text: str, voice: str, out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    failed = 0
    for i, (name, style) in enumerate(STYLES):
        path = out / f"{i + 1}-{name}.wav"
        os.environ["RADAR_TTS_STYLE"] = style
        try:
            gemini_synthesize(text, path, voice=voice)
            print(f"[완료] {path}")
        except TTSError as exc:
            failed += 1
            print(f"[실패] {name}: {exc}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
