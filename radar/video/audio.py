"""WAV 길이 재기·이어 붙이기·무음 만들기 (표준 라이브러리 wave)."""

from __future__ import annotations

import wave
from pathlib import Path

SAMPLE_RATE = 24000


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())


def write_silence(path: Path, secs: float, rate: int = SAMPLE_RATE) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(secs * rate))


def concat_wavs(paths: list[Path], pad_secs: float, out: Path) -> float:
    """같은 형식의 WAV를 각 뒤에 pad_secs 쉼을 넣어 잇는다. 전체 길이를 돌려준다."""
    params = None
    frames = []
    for p in paths:
        with wave.open(str(p), "rb") as w:
            cur = (w.getnchannels(), w.getsampwidth(), w.getframerate())
            if params is None:
                params = cur
            elif cur != params:
                raise ValueError(f"WAV 형식이 다름: {p.name} {cur} != {params}")
            frames.append(w.readframes(w.getnframes()))
    if params is None:
        raise ValueError("이을 WAV가 없음")
    channels, width, rate = params
    pad = b"\x00" * int(pad_secs * rate) * width * channels
    with wave.open(str(out), "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(width)
        w.setframerate(rate)
        for f in frames:
            w.writeframes(f + pad)
    return wav_duration(out)
