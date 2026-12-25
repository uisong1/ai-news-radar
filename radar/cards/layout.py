"""P5 카드: 대본 읽기·줄바꿈·글자 크기 맞춤 (순수 함수).

대본 형식은 radar/script.py(P4)의 render_script와 같다:
앞머리 → 카드 블록들(`---` 구분, "## 카드 N", 문구, 5번 카드 이미지 줄 또는 "(공식 데모 기준)",
"> 내레이션: ...") → 맨 아래 "출처: URL" 줄.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Sequence

MAX_CARDS = 7
POLICY_CARD = 5
BASIS_NOTES = ("공식 데모 기준", "사람 경험 포함", "출처 글 기준")

Measure = Callable[[str], float]

_FRONT_RE = re.compile(r"\A---\n(.*?)\n---\n?", re.DOTALL)
_HEADING_RE = re.compile(r"^##\s*카드\s*(\d+)\s*$")
_IMAGE_RE = re.compile(r"^!\[[^\]]*\]\(([^)\s]+)\)\s*$")
_NOTE_RE = re.compile(r"^\((" + "|".join(BASIS_NOTES) + r")\)\s*$")
_NARRATION_RE = re.compile(r"^>\s*내레이션\s*:\s*(.*)$")
_SCENE_RE = re.compile(r"^>\s*장면\s*:\s*([A-Za-z0-9가-힣_-]+)\s*$")
_BOX_RE = re.compile(r"^>\s*강조\s*:\s*([0-9.]+)\s*,\s*([0-9.]+)\s*,\s*([0-9.]+)\s*,\s*([0-9.]+)\s*$")
_MARK_RE = re.compile(r"\*\*(.+?)\*\*")


def strip_marks(text: str) -> str:
    """`**강조**` 표시를 지운 글."""
    return _MARK_RE.sub(r"\1", text)


def split_marks(text: str) -> list[tuple[str, bool]]:
    """`**강조**` 표시로 나눈 (글, 강조 여부) 조각들."""
    parts, pos = [], 0
    for m in _MARK_RE.finditer(text):
        if m.start() > pos:
            parts.append((text[pos:m.start()], False))
        parts.append((m.group(1), True))
        pos = m.end()
    if pos < len(text):
        parts.append((text[pos:], False))
    return parts


@dataclass(frozen=True)
class Card:
    number: int
    text: str
    narration: str
    image: str | None = None
    basis_note: str | None = None
    scene: str | None = None
    box: tuple[float, float, float, float] | None = None  # 캡처 기준 0~1 (x, y, w, h)


@dataclass(frozen=True)
class Script:
    meta: dict[str, str]
    cards: tuple[Card, ...]
    sources: tuple[str, ...]


def parse_front(text: str) -> tuple[dict[str, str], str]:
    match = _FRONT_RE.match(text)
    if not match:
        return {}, text
    meta = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip().strip('"')
    return meta, text[match.end():]


def _parse_card(block: str) -> Card | None:
    lines = [ln.rstrip() for ln in block.strip().splitlines()]
    if not lines:
        return None
    heading = _HEADING_RE.match(lines[0])
    if not heading:
        return None
    text_lines, narration, image, note, scene, box = [], "", None, None, None, None
    for line in lines[1:]:
        if m := _NARRATION_RE.match(line):
            narration = m.group(1).strip()
        elif m := _SCENE_RE.match(line):
            scene = m.group(1).lower()
        elif m := _BOX_RE.match(line):
            vals = tuple(float(v) for v in m.groups())
            box = vals if all(0 <= v <= 1 for v in vals) else None
        elif m := _IMAGE_RE.match(line):
            image = m.group(1)
        elif m := _NOTE_RE.match(line):
            note = m.group(1)
        elif line.strip():
            text_lines.append(line.strip())
    text = "\n".join(text_lines)
    return Card(int(heading.group(1)), text, strip_marks(narration) or strip_marks(" ".join(text_lines)),
                image, note, scene, box)


def parse_script(text: str) -> Script:
    """대본 → Script. 카드가 없거나, 빈 카드가 있거나, 너무 많으면 ValueError."""
    meta, body = parse_front(text)
    cards, sources = [], []
    for block in re.split(r"\n-{3,}\n", "\n" + body + "\n"):
        for line in block.splitlines():
            if line.startswith("출처:"):
                url = line.split(":", 1)[1].strip()
                if url:
                    sources.append(url)
        card = _parse_card(block)
        if card is not None:
            cards.append(card)
    if not cards:
        raise ValueError("카드가 없음")
    if len(cards) > MAX_CARDS:
        raise ValueError(f"카드가 {MAX_CARDS}장을 넘음: {len(cards)}장")
    empty = [c.number for c in cards if not c.text.strip()]
    if empty:
        raise ValueError(f"빈 카드: {empty}")
    return Script(meta=meta, cards=tuple(cards), sources=tuple(dict.fromkeys(sources)))


def check_policy(script: Script, image_exists: Callable[[str], bool]) -> list[str]:
    """정책 안전 장치(card-video A-6): 5번 카드에 실제 캡처나 기준 표시가 있어야 한다."""
    problems = []
    target = next((c for c in script.cards if c.number == POLICY_CARD), None)
    if target is None:
        if len(script.cards) >= POLICY_CARD:
            problems.append(f"{POLICY_CARD}번 카드가 없음")
    elif target.image:
        if not image_exists(target.image):
            problems.append(f"캡처 파일이 없음: {target.image}")
    elif not target.basis_note:
        problems.append(f"{POLICY_CARD}번 카드에 캡처도 '공식 데모 기준' 표시도 없음")
    if not script.sources:
        problems.append("출처 줄이 없음")
    return problems


# ---------- 줄바꿈·크기 맞춤 ----------

def _split_long_word(word: str, max_width: float, measure: Measure) -> list[str]:
    pieces, current = [], ""
    for ch in word:
        if current and measure(current + ch) > max_width:
            pieces.append(current)
            current = ch
        else:
            current += ch
    if current:
        pieces.append(current)
    return pieces


def wrap_text(text: str, max_width: float, measure: Measure) -> list[str]:
    """띄어쓰기 단위로 줄을 채우고, 한 단어가 너무 길면 글자 단위로 자른다. 원래 줄바꿈은 지킨다."""
    lines: list[str] = []
    for paragraph in text.splitlines() or [""]:
        current = ""
        for word in paragraph.split():
            candidate = f"{current} {word}" if current else word
            if measure(candidate) <= max_width:
                current = candidate
                continue
            if current:
                lines.append(current)
            if measure(word) <= max_width:
                current = word
            else:
                *full, current = _split_long_word(word, max_width, measure)
                lines.extend(full)
        lines.append(current)
    return lines


def fit_font_size(
    text: str,
    box: tuple[float, float],
    sizes: Sequence[int],
    measure_for: Callable[[int], Measure],
    line_spacing: float = 1.35,
) -> tuple[int, list[str]]:
    """상자에 들어가는 가장 큰 글자 크기와 줄 목록. 가장 작은 크기로도 넘치면 ValueError."""
    width, height = box
    for size in sorted(sizes, reverse=True):
        lines = wrap_text(text, width, measure_for(size))
        if len(lines) * size * line_spacing <= height:
            return size, lines
    raise ValueError(f"글이 너무 길어 카드에 안 들어감: {text[:20]}…")


def pick_variant(variants: Sequence[str], previous: str | None) -> str:
    """직전 편과 다른 레이아웃 변형을 차례로 고른다."""
    if previous not in variants:
        return variants[0]
    return variants[(list(variants).index(previous) + 1) % len(variants)]
