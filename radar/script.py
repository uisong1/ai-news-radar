"""⑤ 대본 자동 확정: 분석 + 확인된 사실 (+ 사람 한 줄) → scripts/YYYY-MM-DD.md

형식은 카드 플랜(docs/plans/card-video.plan.md P5)과 맞춘다:
카드 사이 `---`, 5번 카드에 캡처 `![](경로)`, 맨 아래 `출처:` 줄.
"""
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from radar import settings
from radar.verify import VIA_DIRECT, Fact, site_of

PROMPT_PATH = Path(__file__).parent / "prompts" / "script.md"
CARD_COUNT = 6
MAX_CARD_CHARS = 60
BASIS_DEMO = "공식 데모 기준"
BASIS_HUMAN = "사람 경험 포함"
BASIS_SOURCE = "출처 글 기준"   # 근거가 회사 공식 사이트가 아닐 때(개인 블로그 등). "공식"이라 쓰지 않는다


def basis_for(facts: list[Fact], human_line: str) -> str:
    if human_line.strip():
        return BASIS_HUMAN
    official = facts and all(site_of(f.url) in settings.OFFICIAL_SITES for f in facts)
    return BASIS_DEMO if official else BASIS_SOURCE
FIRST_PERSON_RE = re.compile(r"(직접\s*(써|사용해)\s*(봤|보니|본)|제가\s*(써|해)\s*(보|봤)|써\s*보니)")


@dataclass(frozen=True)
class Script:
    title: str
    structure: str
    cards: tuple[str, ...]
    narration: tuple[str, ...]


def build_user_text(row: dict, analysis_md: str, facts: list[Fact], human_line: str, avoid: list[str]) -> str:
    lines = [f"주제: {row.get('제목', '')} ({row.get('링크', '')})", "", "확인된 사실:"]
    lines += [f"- {f.claim} (근거: \"{f.quote}\" — {f.url})" + (f" / 한국: {f.korea}" if f.korea else "")
              + (f" [{f.via}]" if f.via != VIA_DIRECT else "") for f in facts]
    lines += ["", f"사람 한 줄: {human_line.strip() or '(없음)'}",
              f"피할 구조: {', '.join(avoid) or '(없음)'}", "", "참고 분석(구조만 참고):", analysis_md.strip()]
    return "\n".join(lines)


def parse_script(data: dict, human_line: str) -> Script:
    """모델 응답 검사. 규칙을 어기면 ValueError (대본을 만들지 않음)."""
    cards = data.get("cards")
    narration = data.get("narration") or cards
    if not isinstance(cards, list) or len(cards) != CARD_COUNT or not all(isinstance(c, str) and c.strip() for c in cards):
        raise ValueError(f"카드는 글 {CARD_COUNT}장이어야 함")
    if not isinstance(narration, list) or len(narration) != CARD_COUNT:
        raise ValueError("내레이션 수가 카드 수와 다름")
    too_long = [i + 1 for i, c in enumerate(cards) if len(c.replace("**", "").strip()) > MAX_CARD_CHARS]
    if too_long:
        raise ValueError(f"카드 문구가 {MAX_CARD_CHARS}자를 넘음: {too_long}")
    if not human_line.strip() and any(FIRST_PERSON_RE.search(t) for t in cards + narration if isinstance(t, str)):
        raise ValueError("사람 한 줄이 없는데 1인칭 체험 표현이 있음")
    return Script(
        title=str(data.get("title") or "").strip()[:60],
        structure=str(data.get("structure") or "").strip(),
        cards=tuple(c.strip() for c in cards),
        narration=tuple(str(n).strip() for n in narration),
    )


def render_script(day: date, row: dict, script: Script, facts: list[Fact], screenshot: str | None,
                  human_line: str) -> str:
    basis = basis_for(facts, human_line)
    front = ["---", f"date: {day.isoformat()}", f"id: {row.get('id', '')}", f"structure: {script.structure}",
             f'title: "{script.title.replace(chr(34), chr(39))}"', f"basis: {basis}", f"checked: {checked_line(facts)}", "---"]
    blocks = []
    for i, (card, said) in enumerate(zip(script.cards, script.narration), 1):
        lines = [f"## 카드 {i}", card]
        if i == 5:
            lines.append(f"![]({screenshot})" if screenshot else f"({basis})")
        lines.append(f"> 내레이션: {said}")
        blocks.append("\n".join(lines))
    sources = "\n".join(f"출처: {u}" for u in dict.fromkeys(f.url for f in facts))
    return "\n".join(front) + "\n\n" + "\n\n---\n\n".join(blocks) + "\n\n---\n\n" + sources + "\n"


def checked_line(facts: list[Fact]) -> str:
    """사실을 어떻게 확인했는지 한 줄(예: "직접 대조 2, Gemini 확인 1")."""
    counts = {}
    for f in facts:
        counts[f.via] = counts.get(f.via, 0) + 1
    return ", ".join(f"{via} {n}" for via, n in counts.items())


def recent_structures(scripts_dir: Path, today: date, n: int) -> list[str]:
    """오늘보다 앞선 대본 n편의 구조 유형."""
    if not scripts_dir.exists():
        return []
    found = []
    for path in sorted(scripts_dir.glob("*.md"), reverse=True):
        if path.stem >= today.isoformat():
            continue
        m = re.search(r"^structure:\s*(.+)$", path.read_text(encoding="utf-8"), re.M)
        if m:
            found.append(m.group(1).strip())
        if len(found) >= n:
            break
    return found
