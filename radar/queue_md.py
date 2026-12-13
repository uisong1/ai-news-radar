"""대기 목록 옵시디언 노트 vault/수집/YYYY-MM-DD.md 만들기 (플랜 4절)."""

import json
import re
from datetime import date, timedelta
from pathlib import Path

from radar import settings
from radar.score import Scored

PLATFORM_NAMES = {"youtube": "YouTube", "hn": "HN"}


def analysis_link(day: date, entry: Scored) -> str:
    return f"[[분석/{day.isoformat()}-{entry.item.platform}-{entry.item.item_id}]]"


def korean_number(value: float) -> str:
    """12345 → '1.2만', 1200000 → '120만', 950 → '950'."""
    if value >= 10_000:
        text = f"{value / 10_000:.1f}".rstrip("0").rstrip(".")
        return f"{text}만"
    return f"{value:,.0f}"


def _cell(text: str) -> str:
    cleaned = " ".join(text.split())
    for char in ("\\", "|", "[", "]"):
        cleaned = cleaned.replace(char, "\\" + char)
    return cleaned


def metrics_text(entry: Scored) -> str:
    item = entry.item
    parts = []
    if item.platform == "youtube":
        parts.append(f"조회 {korean_number(item.views or 0)}")
        if entry.multiplier is not None:
            parts.append(f"평소의 {entry.multiplier:.1f}배")
        if entry.velocity is not None:
            parts.append(f"시간당 {korean_number(entry.velocity)}")
    else:
        parts.append(f"{item.likes}점")
        if item.comments is not None:
            parts.append(f"댓글 {item.comments}")
        if entry.velocity is not None:
            parts.append(f"시간당 {entry.velocity:.0f}점")
    return " · ".join(parts)


def reasons_text(entry: Scored) -> str:
    reasons = []
    if entry.multiplier is not None and entry.multiplier >= settings.HOT_MULTIPLIER:
        reasons.append(f"🔥 평소의 {entry.multiplier:.1f}배")
    if entry.cross:
        reasons.append("교차 화제(" + ", ".join(entry.item.keywords) + ")")
    reasons.append(f"점수 {entry.score:.2f}")
    return ", ".join(reasons)


def render(day: date, ranked: list[Scored], picked: Scored | None,
           collected: dict[str, int], passed: int, notes: list[str]) -> str:
    """노트 전체 텍스트. 맨 위 YAML, 아래 상위 N개 표."""
    total = sum(collected.values())
    front = [
        "---",
        f"date: {day.isoformat()}",
        f"collected: {total}",
        f"passed: {passed}",
    ]
    if picked is not None:
        front += [
            f"selected: {json.dumps(f'{picked.item.platform}-{picked.item.item_id}')}",
            f"selected_title: {json.dumps(picked.item.title, ensure_ascii=False)}",
            f"selected_url: {json.dumps(picked.item.url)}",
            f"selected_keywords: {json.dumps(list(picked.item.keywords), ensure_ascii=False)}",
        ]
    else:
        front.append("selected: null")
    front.append("---")

    counts = ", ".join(f"{PLATFORM_NAMES.get(p, p)} {n}" for p, n in sorted(collected.items()))
    body = [
        "",
        f"# {day.isoformat()} AI 소식 대기 목록",
        "",
        f"수집 {total}건({counts}) → 통과 {passed}건 → 상위 {len(ranked)}개.",
    ]
    body += [f"- {note}" for note in notes]
    body.append("")
    if picked is not None:
        body.append(f"**자동 선택:** {_cell(picked.item.title)} {analysis_link(day, picked)}")
        body.append("")
    if not ranked:
        body.append("오늘은 기준을 통과한 소식이 없어요.")
        return "\n".join(front + body) + "\n"

    body += [
        "| 순위 | 플랫폼 | 제목 | 수치 | 뽑힌 이유 | 분석 |",
        "|---|---|---|---|---|---|",
    ]
    for rank, entry in enumerate(ranked, start=1):
        item = entry.item
        title = f"[{_cell(item.title)}]({item.url})"
        if item.discussion_url and item.discussion_url != item.url:
            title += f" ([토론]({item.discussion_url}))"
        author = f" · {_cell(item.author)}" if item.author else ""
        body.append(
            f"| {rank} | {PLATFORM_NAMES.get(item.platform, item.platform)}{author} | {title} "
            f"| {metrics_text(entry)} | {_cell(reasons_text(entry))} | {analysis_link(day, entry)} |"
        )
    return "\n".join(front + body) + "\n"


_SELECTED_KEYWORDS = re.compile(r"^selected_keywords: (.+)$", re.MULTILINE)


def parse_selected_keywords(text: str) -> tuple[str, ...]:
    match = _SELECTED_KEYWORDS.search(text)
    if not match:
        return ()
    try:
        value = json.loads(match.group(1))
    except json.JSONDecodeError:
        return ()
    return tuple(v for v in value if isinstance(v, str)) if isinstance(value, list) else ()


def recent_selected_keywords(folder: Path, today: date, days: int = settings.RECENT_PICK_DAYS) -> frozenset[str]:
    """최근 days일(오늘 제외) 노트에서 자동 선택된 도구 키워드."""
    keywords: set[str] = set()
    for offset in range(1, days + 1):
        note = folder / f"{(today - timedelta(days=offset)).isoformat()}.md"
        if note.is_file():
            keywords.update(parse_selected_keywords(note.read_text(encoding="utf-8")))
    return frozenset(keywords)
