"""P6 CLI: scripts/날짜.md + out/날짜/card_*.png → video_9x16.mp4, subtitles.srt, captions.md

    RADAR_TTS=google GOOGLE_TTS_API_KEY=... python -m radar.video 2027-01-11 [--root .]
    RADAR_TTS=silent python -m radar.video 2027-01-11   # 무음 미리보기(게시 금지)
"""

from __future__ import annotations

import argparse
import logging
import subprocess
import sys
from pathlib import Path

from radar.cards.layout import parse_script
from radar.cards.style import FONT_DIR

from . import tts
from .audio import concat_wavs
from .ffmpeg_cmd import concat_list, video_cmd
from .package import build_captions, render_captions
from .timing import (CARD_PAD_SEC, apply_pronunciation, build_timeline, card_cues,
                     length_warning, parse_pronunciation, to_srt)

log = logging.getLogger(__name__)
PRONUNCIATION = Path(__file__).parent / "pronunciation.txt"


def build_video(root: Path, day: str, provider: str) -> Path:
    script = parse_script((root / "scripts" / f"{day}.md").read_text(encoding="utf-8"))
    out_dir = root / "out" / day
    cards = [f"card_{c.number:02d}.png" for c in script.cards]
    missing = [name for name in cards if not (out_dir / name).is_file()]
    if missing:
        raise ValueError(f"카드 PNG가 없음(먼저 python -m radar.cards {day}): {missing}")

    rules = parse_pronunciation(PRONUNCIATION.read_text(encoding="utf-8"))
    audio_dir = out_dir / "audio"
    audio_dir.mkdir(exist_ok=True)
    wavs, secs = [], []
    for card in script.cards:
        wav = audio_dir / f"card_{card.number:02d}.wav"
        secs.append(tts.synthesize(apply_pronunciation(card.narration, rules), wav, provider))
        wavs.append(wav)

    timeline = build_timeline(secs)
    total = concat_wavs(wavs, CARD_PAD_SEC, out_dir / "narration.wav")
    cues = [cue for card, seg, sec in zip(script.cards, timeline, secs)
            for cue in card_cues(card.narration, seg.start, sec)]
    (out_dir / "subtitles.srt").write_text(to_srt(cues), encoding="utf-8")
    (out_dir / "cards.txt").write_text(
        concat_list(cards, [s.end - s.start for s in timeline]), encoding="utf-8")

    cmd = video_cmd("cards.txt", "narration.wav", "subtitles.srt", str(FONT_DIR.resolve()),
                    "video_9x16.mp4")
    try:
        subprocess.run(cmd, cwd=out_dir, check=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise RuntimeError(f"ffmpeg 실패(맥은 brew install ffmpeg): {exc}") from exc

    captions = out_dir / "captions.md"
    # 앱에서 고친 캡션을 덮어쓰지 않는다. 이미 있으면 초안은 따로 둔다.
    target = captions if not captions.exists() else out_dir / "captions.draft.md"
    target.write_text(render_captions(build_captions(script)), encoding="utf-8")

    notes = [f"tts: {provider}", f"length: {total:.1f}s"]
    if provider == "silent":
        notes.append("주의: 무음 미리보기. 게시 금지")
    if warning := length_warning(total):
        notes.append(f"경고: {warning}")
        log.warning(warning)
    (out_dir / "video_meta.txt").write_text("\n".join(notes) + "\n", encoding="utf-8")
    log.info("영상 %.1f초 → %s", total, out_dir / "video_9x16.mp4")
    return out_dir / "video_9x16.mp4"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="대본 + 카드 → TTS 영상·자막·캡션")
    parser.add_argument("day", help="YYYY-MM-DD")
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        provider = tts.provider_from_env()
        build_video(Path(args.root), args.day, provider)
    except (OSError, ValueError, RuntimeError) as exc:
        log.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
