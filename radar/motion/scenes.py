"""카드 → 장면 종류·데이터 (순수 함수). docs/plans/motion-video.plan.md 3장.

장면 종류는 video/src/types.ts의 Scene과 같다.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from radar.cards.layout import Card, split_marks, strip_marks

SCENE_TYPES = ("hook", "text", "screen", "number", "list", "compare", "outro")
NUMBER_MAX_CHARS = 34
UNITS = ("시간", "달러", "분", "초", "원", "%", "배", "개", "만", "억", "천", "명", "장", "줄",
         "일", "주", "달", "년", "GB", "TB", "MB", "x", "X")
_NUMBER_RE = re.compile(
    r"(?<![A-Za-z0-9.\-])(?P<prefix>\$|₩)?(?P<num>\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s?(?P<unit>"
    + "|".join(re.escape(u) for u in UNITS) + r")?"
)
_VS_RE = re.compile(r"\s+(?:vs\.?|VS|대신)\s+")


@dataclass(frozen=True)
class NumberInfo:
    prefix: str
    value: float
    decimals: int
    suffix: str


def find_number(text: str) -> NumberInfo | None:
    """단위나 통화 기호가 붙은 숫자가 정확히 하나면 돌려준다. 버전 번호(GPT-4.1)는 뺀다."""
    plain = strip_marks(text)
    if len(plain) > NUMBER_MAX_CHARS:
        return None
    hits = [m for m in _NUMBER_RE.finditer(plain) if m.group("unit") or m.group("prefix")]
    if len(hits) != 1:
        return None
    m = hits[0]
    raw = m.group("num").replace(",", "")
    decimals = len(raw.split(".")[1]) if "." in raw else 0
    return NumberInfo(m.group("prefix") or "", float(raw), decimals, m.group("unit") or "")


def find_compare(text: str) -> tuple[str, str] | None:
    parts = _VS_RE.split(strip_marks(text).replace("\n", " "), maxsplit=1)
    if len(parts) == 2 and all(p.strip() for p in parts):
        return parts[0].strip(), parts[1].strip()
    return None


def list_items(text: str) -> tuple[str, list[str]] | None:
    """줄이 3개 이상이면 첫 줄은 제목, 나머지(2~4개)는 목록."""
    lines = [ln.strip(" -•·") for ln in text.splitlines() if ln.strip()]
    if 3 <= len(lines) <= 5:
        return lines[0], [strip_marks(ln) for ln in lines[1:]]
    return None


def choose_scene(card: Card, index: int, total: int, has_image: bool) -> str:
    """대본 힌트(> 장면:)가 맞으면 따르고, 아니면 규칙으로 고른다."""
    hint = card.scene if card.scene in SCENE_TYPES else None
    if hint == "screen" and not has_image:
        hint = None
    if hint == "number" and not find_number(card.text):
        hint = None
    if hint == "list" and not list_items(card.text):
        hint = None
    if hint == "compare" and not find_compare(card.text):
        hint = None
    if hint:
        return hint
    if index == 0:
        return "hook"
    if index == total - 1:
        return "outro"
    if has_image:
        return "screen"
    if find_compare(card.text):
        return "compare"
    if list_items(card.text):
        return "list"
    if find_number(card.text):
        return "number"
    return "text"


def segs(text: str) -> list[dict]:
    return [{"text": t, "em": em} for t, em in split_marks(text)]


def lines_of(text: str) -> list[list[dict]]:
    return [segs(ln.strip()) for ln in text.splitlines() if ln.strip()]


def em_terms(text: str) -> list[str]:
    return [t.strip() for t, em in split_marks(text) if em and t.strip()]
