"""P6 영상: 문장 나누기·발음 치환·타임라인·자막(SRT) (순수 함수)."""

from __future__ import annotations

import re
from dataclasses import dataclass

CARD_PAD_SEC = 0.35
TARGET_MIN_SEC, TARGET_MAX_SEC = 30.0, 40.0  # video-length.plan.md (2026-12-20 사용자 결정)
CAPTION_MAX_CHARS = 16

# 문장 끝: . ! ? … 뒤에 공백. "4.1"은 뒤에 공백이 없어 안 나뉘고, "e.g."같은 영문 약어는 다시 붙인다.
_SENT_END_RE = re.compile(r"(?<=[.!?…])\s+")
_ABBREV_RE = re.compile(r"(?:\b[A-Za-z]\.){1,3}$")


def split_sentences(text: str) -> list[str]:
    parts = _SENT_END_RE.split(text.strip())
    sentences: list[str] = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        if sentences and _ABBREV_RE.search(sentences[-1]):
            sentences[-1] = f"{sentences[-1]} {part}"
        else:
            sentences.append(part)
    return sentences


def parse_pronunciation(text: str) -> dict[str, str]:
    """`원문 → 읽기` 또는 `원문 = 읽기` 줄 모음. #은 주석."""
    rules = {}
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        for sep in ("→", "=", "->"):
            if sep in line:
                src, dst = (s.strip() for s in line.split(sep, 1))
                if src and dst:
                    rules[src] = dst
                break
    return rules


def apply_pronunciation(text: str, rules: dict[str, str]) -> str:
    """TTS 입력에만 쓴다(자막은 원문). 긴 것부터 바꿔 겹침을 피한다."""
    for src in sorted(rules, key=len, reverse=True):
        text = re.sub(rf"(?<![A-Za-z0-9]){re.escape(src)}(?![A-Za-z0-9])", rules[src], text)
    return text


@dataclass(frozen=True)
class Segment:
    card: int
    start: float
    end: float


def build_timeline(audio_secs: list[float], pad: float = CARD_PAD_SEC) -> list[Segment]:
    """카드별 음성 길이 → 카드 구간. 각 카드 뒤에 짧은 쉼."""
    if any(d <= 0 for d in audio_secs):
        raise ValueError("음성 길이는 0보다 커야 함")
    segments, t = [], 0.0
    for i, d in enumerate(audio_secs, 1):
        segments.append(Segment(i, round(t, 3), round(t + d + pad, 3)))
        t += d + pad
    return segments


def length_warning(total: float) -> str | None:
    if total < TARGET_MIN_SEC:
        return f"영상이 {total:.1f}초로 목표({TARGET_MIN_SEC:.0f}~{TARGET_MAX_SEC:.0f}초)보다 짧음"
    if total > TARGET_MAX_SEC:
        return f"영상이 {total:.1f}초로 목표({TARGET_MIN_SEC:.0f}~{TARGET_MAX_SEC:.0f}초)보다 김"
    return None


def split_caption(sentence: str, max_chars: int = CAPTION_MAX_CHARS) -> list[str]:
    """자막 한 줄 길이로 나눈다. 띄어쓰기 단위, 긴 단어는 글자 단위."""
    chunks, current = [], ""
    for word in sentence.split():
        candidate = f"{current} {word}" if current else word
        if len(candidate) <= max_chars:
            current = candidate
            continue
        if current:
            chunks.append(current)
        while len(word) > max_chars:
            chunks.append(word[:max_chars])
            word = word[max_chars:]
        current = word
    if current:
        chunks.append(current)
    return chunks


@dataclass(frozen=True)
class Cue:
    start: float
    end: float
    text: str


def card_cues(narration: str, start: float, speech_secs: float) -> list[Cue]:
    """카드 한 장의 내레이션을 자막 조각으로 나누고, 글자 수 비율로 시간을 나눈다."""
    chunks = [c for s in split_sentences(narration) for c in split_caption(s)]
    total_chars = sum(len(c) for c in chunks)
    if not chunks or total_chars == 0:
        return []
    cues, t = [], start
    for chunk in chunks:
        dur = speech_secs * len(chunk) / total_chars
        cues.append(Cue(round(t, 3), round(t + dur, 3), chunk))
        t += dur
    return cues


def _srt_time(sec: float) -> str:
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def to_srt(cues: list[Cue]) -> str:
    blocks = [f"{i}\n{_srt_time(c.start)} --> {_srt_time(c.end)}\n{c.text}\n"
              for i, c in enumerate(cues, 1)]
    return "\n".join(blocks)
