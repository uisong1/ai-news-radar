"""배포 꾸러미: 플랫폼별 캡션 초안 captions.md (순수 함수).

형식은 대시보드(P8)가 읽는 `## YouTube / ## 인스타 / ## 틱톡 / ## X` 절과 같다.
"""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse

from radar.cards.layout import Script, strip_marks

PLATFORMS = ("YouTube", "인스타", "틱톡", "X")
LIMITS = {"YouTube": 5000, "인스타": 2200, "틱톡": 2200}
X_MAX_WEIGHT = 280
TTS_NOTE = "AI 음성(TTS)으로 읽었어요."
HASHTAGS = {
    "YouTube": "#Shorts #AI도구 #오늘의AI한장",
    "인스타": "#AI도구 #업무자동화 #오늘의AI한장",
    "틱톡": "#AI도구 #오늘의AI한장",
}


def x_weight(text: str) -> int:
    """X 글자 수 근사: 라틴·기호는 1, 한글 등은 2(X 가중치 규칙)."""
    return sum(1 if ord(ch) <= 0x10FF else 2 for ch in text)


def trim_to_weight(text: str, max_weight: int) -> str:
    if x_weight(text) <= max_weight:
        return text
    out, weight = "", 0
    for ch in text:
        w = 1 if ord(ch) <= 0x10FF else 2
        if weight + w > max_weight - 1:
            break
        out += ch
        weight += w
    return out.rstrip() + "…"


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _domains(sources: tuple[str, ...]) -> str:
    hosts = [urlparse(u).netloc.removeprefix("www.") for u in sources]
    return ", ".join(dict.fromkeys(h for h in hosts if h))


def build_captions(script: Script) -> dict[str, str]:
    cards = [_one_line(strip_marks(c.text)) for c in script.cards]
    hook, body = cards[0], cards[1:-1]
    basis = script.meta.get("basis", "")
    basis_line = f"({basis})" if basis else ""
    bullets = "\n".join(f"- {c}" for c in body)
    links = "\n".join(f"출처: {u}" for u in script.sources)
    domains = _domains(script.sources)

    youtube = "\n".join(x for x in [hook, "", bullets, "", basis_line, links, TTS_NOTE, "",
                                    HASHTAGS["YouTube"]] if x is not None)
    insta = "\n".join([hook, "", bullets, "", basis_line, f"출처: {domains}", TTS_NOTE, "",
                       HASHTAGS["인스타"]])
    tiktok = "\n".join([hook, basis_line, f"출처: {domains}", HASHTAGS["틱톡"]])
    # X는 링크를 넣으면 글 값이 비싸서(2026-12 $0.20) 도메인만 적는다.
    x_text = trim_to_weight(f"{hook} {cards[1] if len(cards) > 1 else ''} 출처: {domains}".strip(),
                            X_MAX_WEIGHT)
    caps = {"YouTube": youtube, "인스타": insta, "틱톡": tiktok, "X": x_text}
    return {p: _clip(p, "\n".join(line for line in t.splitlines()).strip()) for p, t in caps.items()}


def _clip(platform: str, text: str) -> str:
    limit = LIMITS.get(platform)
    return text if limit is None or len(text) <= limit else text[: limit - 1] + "…"


def render_captions(caps: dict[str, str]) -> str:
    return "\n".join(f"## {p}\n\n{caps.get(p, '').strip()}\n" for p in PLATFORMS)


def write_captions(out_dir: Path, text: str) -> Path:
    """캡션 저장. 사람이 앱에서 고친 captions.md는 덮어쓰지 않고 captions.draft.md에 둔다.
    지난번 자동으로 쓴 그대로(captions.auto.md와 같음)면 새 내용으로 바꾼다(대본이 바뀌었는데 옛 캡션이 남지 않게)."""
    captions, auto = out_dir / "captions.md", out_dir / "captions.auto.md"
    untouched = captions.exists() and auto.exists() and captions.read_text(encoding="utf-8") == auto.read_text(encoding="utf-8")
    if captions.exists() and not untouched:
        target = out_dir / "captions.draft.md"
        target.write_text(text, encoding="utf-8")
        return target
    captions.write_text(text, encoding="utf-8")
    auto.write_text(text, encoding="utf-8")
    return captions
