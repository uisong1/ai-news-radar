"""대본 + 음성 길이(+ 단어 시각) → Remotion props JSON (순수 함수).

모양은 video/src/types.ts의 ShortProps와 같다. 두 쪽을 같이 고친다.
"""

from __future__ import annotations

import re
import struct
from typing import Callable
from urllib.parse import urlparse

from radar.cards.layout import Card, Script, strip_marks
from radar.video.timing import CARD_PAD_SEC, build_timeline

from .scenes import choose_scene, em_terms, find_compare, find_number, lines_of, list_items, segs

FPS = 30
ACCENT = "#C6FF3D"  # video/src/ui/theme.ts THEMES.neon 과 같게
THEME = "neon"
HAND_SIGNATURE = "오늘의 AI 한 장"
TAIL_SEC = 0.6
WordTimes = list[tuple[str, float, float]]  # (단어, 시작초, 끝초) 카드 안에서의 시각


def png_size(data: bytes) -> tuple[int, int] | None:
    """PNG 머리에서 (너비, 높이). PNG가 아니면 None."""
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", data[16:24])


def estimate_word_times(narration: str, speech_secs: float) -> WordTimes:
    """단어 시각을 모를 때: 글자 수 비율로 나눈다."""
    words = narration.split()
    total = sum(len(w) for w in words)
    if not words or total == 0:
        return []
    out, t = [], 0.0
    for w in words:
        d = speech_secs * len(w) / total
        out.append((w, round(t, 3), round(t + d, 3)))
        t += d
    return out


def _is_em(word: str, terms: list[str]) -> bool:
    core = re.sub(r"[^\w가-힣$%]", "", word)
    return bool(core) and any(core in t.replace(" ", "") or t.replace(" ", "") in core for t in terms
                              if len(t.replace(" ", "")) >= 2)


def short_url(url: str) -> str:
    p = urlparse(url)
    host = p.netloc.removeprefix("www.")
    path = p.path if len(p.path) <= 28 else p.path[:27] + "…"
    return host + (path if path not in ("", "/") else "")


def source_line(sources: tuple[str, ...], basis: str) -> str:
    hosts = ", ".join(dict.fromkeys(urlparse(u).netloc.removeprefix("www.") for u in sources if u))
    parts = [p for p in (f"출처: {hosts}" if hosts else "", basis) if p]
    return " · ".join(parts)


def _scene(card: Card, kind: str, badge: str, url: str, image: str | None,
           box: dict | None, note: str | None, aspect: float = 0.75) -> dict:
    if kind == "hook":
        return {"type": "hook", "lines": lines_of(card.text), "badge": badge}
    if kind == "screen":
        return {"type": "screen", "lines": lines_of(card.text), "image": image, "aspect": aspect, "url": url,
                "badge": badge, "note": note, "box": box}
    if kind == "number":
        n = find_number(card.text)
        return {"type": "number", "value": n.value, "prefix": n.prefix, "suffix": n.suffix,
                "decimals": n.decimals, "label": segs(card.text.replace("\n", " "))}
    if kind == "list":
        title, items = list_items(card.text)
        return {"type": "list", "title": segs(title), "items": items}
    if kind == "compare":
        left, right = find_compare(card.text)
        return {"type": "compare", "left": left, "right": right, "title": []}
    if kind == "outro":
        return {"type": "outro", "lines": lines_of(card.text), "script": HAND_SIGNATURE}
    return {"type": "text", "lines": lines_of(card.text), "note": note}


def _box_for_width(card: Card, size: tuple[int, int] | None) -> dict | None:
    """캡처 기준(0~1) 상자를 '너비 기준' 좌표로 바꾼다(Window.tsx가 너비로만 맞춤)."""
    if not card.box or not size:
        return None
    x, y, w, h = card.box
    ratio = size[1] / size[0]
    return {"x": x, "y": round(y * ratio, 4), "w": w, "h": round(h * ratio, 4)}


def build_props(
    script: Script,
    speech_secs: list[float],
    word_times: list[WordTimes | None],
    image_for: Callable[[Card], tuple[str, tuple[int, int] | None] | None],
    audio: str | None,
    accent: str = ACCENT,
    fps: int = FPS,
) -> dict:
    """image_for(card) → (public 안 경로, (너비, 높이)) 또는 None."""
    if len(speech_secs) != len(script.cards) or len(word_times) != len(script.cards):
        raise ValueError("카드 수와 음성 수가 다름")
    timeline = build_timeline(speech_secs)
    badge = script.meta.get("title", "").strip() or HAND_SIGNATURE
    url = short_url(script.sources[0]) if script.sources else ""
    total = len(script.cards)
    scenes, words = [], []
    for i, (card, seg, secs, wt) in enumerate(zip(script.cards, timeline, speech_secs, word_times)):
        img = image_for(card)
        kind = choose_scene(card, i, total, img is not None)
        start_f = round(seg.start * fps)
        end_f = round((seg.end + (TAIL_SEC if i == total - 1 else 0)) * fps)
        size = img[1] if img else None
        aspect = round(size[1] / size[0], 4) if size else 0.75
        scene = _scene(card, kind, badge, url, img[0] if img else None,
                       _box_for_width(card, size), card.basis_note, aspect)
        scenes.append({**scene, "from": start_f, "duration": end_f - start_f})
        terms = em_terms(card.text)
        for word, ws, we in (wt if wt is not None else estimate_word_times(card.narration, secs)):
            words.append({"text": word, "startMs": round((seg.start + ws) * 1000),
                          "endMs": round((seg.start + we) * 1000), "em": _is_em(word, terms)})
    return {
        "durationInFrames": scenes[-1]["from"] + scenes[-1]["duration"],
        "audio": audio,
        "accent": accent,
        "theme": THEME,
        "scenes": scenes,
        "words": words,
        "source": source_line(script.sources, script.meta.get("basis", "")),
    }


__all__ = ["build_props", "estimate_word_times", "png_size", "short_url", "source_line",
           "CARD_PAD_SEC", "strip_marks"]
