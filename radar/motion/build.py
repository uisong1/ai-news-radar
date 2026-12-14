"""영상 v2 CLI: scripts/날짜.md → TTS → props.json → Remotion 렌더 → out/날짜/video_9x16.mp4

    GEMINI_API_KEY=... python -m radar.motion 2027-01-11 [--root .]   # 기본 RADAR_TTS=gemini
    RADAR_TTS=silent python -m radar.motion 2027-01-11      # 무음 미리보기(게시 금지)

처음 한 번: cd video && npm ci
브라우저: 맥은 Remotion이 받아 씀. 이미 있는 Chromium을 쓰려면 RADAR_CHROME=/경로.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path

from radar.cards.layout import Card, check_policy, parse_script
from radar.video import tts
from radar.video.audio import concat_wavs
from radar.video.build_video import PRONUNCIATION
from radar.video.package import build_captions, render_captions
from radar.video.timing import (CARD_PAD_SEC, Cue, apply_pronunciation, length_warning,
                                parse_pronunciation, split_caption, to_srt)

from .props import WordTimes, build_props, png_size

log = logging.getLogger(__name__)
RUN_DIR = "_run"


def _resolve(root: Path, rel: str) -> Path | None:
    path = (root / rel).resolve()
    if root.resolve() not in path.parents or not path.is_file():
        return None
    return path


def _map_word_times(original: str, spoken_times: WordTimes | None) -> WordTimes | None:
    """발음 치환 뒤 단어 수가 같으면 원문 단어에 시각을 옮긴다. 다르면 None."""
    words = original.split()
    if spoken_times is None or len(spoken_times) != len(words):
        return None
    return [(w, s, e) for w, (_, s, e) in zip(words, spoken_times)]


def _cues(words: list[dict]) -> list[Cue]:
    """단어 자막을 SRT용 줄로 묶는다(16자 안팎)."""
    cues, buf = [], []
    for w in words:
        buf.append(w)
        text = " ".join(x["text"] for x in buf)
        if len(text) >= 14 or text.endswith((".", "?", "!")):
            cues.append(Cue(buf[0]["startMs"] / 1000, buf[-1]["endMs"] / 1000, text))
            buf = []
    if buf:
        cues.append(Cue(buf[0]["startMs"] / 1000, buf[-1]["endMs"] / 1000, " ".join(x["text"] for x in buf)))
    return [c for c in cues if split_caption(c.text)]


def build(root: Path, day: str, provider: str, video_dir: Path) -> Path:
    script = parse_script((root / "scripts" / f"{day}.md").read_text(encoding="utf-8"))
    problems = check_policy(script, lambda rel: _resolve(root, rel) is not None)
    if problems:
        raise ValueError("영상을 만들지 않음: " + "; ".join(problems))
    out_dir = root / "out" / day
    audio_dir = out_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    rules = parse_pronunciation(PRONUNCIATION.read_text(encoding="utf-8"))
    wavs, secs, times = [], [], []
    for card in script.cards:
        wav = audio_dir / f"card_{card.number:02d}.wav"
        dur, spoken = tts.synthesize_words(apply_pronunciation(card.narration, rules), wav, provider)
        wavs.append(wav)
        secs.append(dur)
        times.append(_map_word_times(card.narration, spoken))
    total = concat_wavs(wavs, CARD_PAD_SEC, out_dir / "narration.wav")

    public_run = video_dir / "public" / RUN_DIR
    if public_run.exists():
        shutil.rmtree(public_run)
    public_run.mkdir(parents=True)
    shutil.copy(out_dir / "narration.wav", public_run / "narration.wav")

    def image_for(card: Card):
        src = _resolve(root, card.image) if card.image else None
        if src is None:
            return None
        name = f"card_{card.number:02d}{src.suffix.lower()}"
        shutil.copy(src, public_run / name)
        return f"{RUN_DIR}/{name}", png_size(src.read_bytes()[:32])

    props = build_props(script, secs, times, image_for, f"{RUN_DIR}/narration.wav")
    props_path = out_dir / "props.json"
    props_path.write_text(json.dumps(props, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / "subtitles.srt").write_text(to_srt(_cues(props["words"])), encoding="utf-8")

    _render(video_dir, props_path.resolve(), (out_dir / "video_9x16.mp4").resolve())

    captions = out_dir / "captions.md"
    target = captions if not captions.exists() else out_dir / "captions.draft.md"
    target.write_text(render_captions(build_captions(script)), encoding="utf-8")
    notes = [f"engine: remotion v2", f"tts: {provider}", f"length: {total:.1f}s",
             "scenes: " + ", ".join(s["type"] for s in props["scenes"])]
    if provider == "silent":
        notes.append("주의: 무음 미리보기. 게시 금지")
    if warning := length_warning(total):
        notes.append(f"경고: {warning}")
    (out_dir / "video_meta.txt").write_text("\n".join(notes) + "\n", encoding="utf-8")
    log.info("영상 %.1f초 → %s", total, out_dir / "video_9x16.mp4")
    return out_dir / "video_9x16.mp4"


def render_cmd(props: Path, out: Path, chrome: str | None) -> list[str]:
    cmd = ["npx", "remotion", "render", "src/index.ts", "Short", str(out), f"--props={props}",
           "--log=error"]
    if chrome:
        cmd.append(f"--browser-executable={chrome}")
    return cmd


def _render(video_dir: Path, props: Path, out: Path) -> None:
    if not (video_dir / "node_modules").is_dir():
        raise RuntimeError(f"Remotion이 설치되지 않음: cd {video_dir} && npm ci")
    cmd = render_cmd(props, out, os.environ.get("RADAR_CHROME"))
    try:
        subprocess.run(cmd, cwd=video_dir, check=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise RuntimeError(f"Remotion 렌더 실패: {exc}") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="대본 → 움직이는 쇼츠(Remotion)")
    parser.add_argument("day", help="YYYY-MM-DD")
    parser.add_argument("--root", default=".")
    parser.add_argument("--video-dir", default=str(Path(__file__).resolve().parents[2] / "video"))
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        build(Path(args.root), args.day, tts.provider_from_env(), Path(args.video_dir))
    except (OSError, ValueError, RuntimeError) as exc:
        log.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
