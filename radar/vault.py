"""옵시디언 vault/수집/YYYY-MM-DD.md 읽고 쓰기.

모양은 P8 대시보드와의 약속 (docs/plans/p8-app.plan.md 2절, pipeline.plan.md 4절).
"""
import re
from datetime import date, timedelta
from pathlib import Path

from radar.score import Scored, topics_of

COLUMNS = ("순위", "id", "플랫폼", "제목", "링크", "조회", "배수", "속도", "뽑힌 이유", "분석")
_FRONT_RE = re.compile(r"^---\n(.*?)\n---\n", re.S)


def _cell(text) -> str:
    """대시보드 표 파서는 모든 | 에서 칸을 나누므로 전각 ｜로 바꾼다."""
    return str(text).replace("|", "｜").replace("\n", " ").strip()


def _views_cell(s: Scored) -> str:
    if s.item.views is not None:
        return str(s.item.views)
    return f"{s.item.likes or 0}점"


def _row(rank: int, s: Scored, day: date) -> str:
    it = s.item
    cells = (
        rank, it.item_id, it.platform, it.title, it.url, _views_cell(s),
        f"{s.ratio:.1f}" if s.ratio is not None else "-",
        f"{s.velocity:.0f}/h", s.reason, f"[[분석/{day.isoformat()}-{it.item_id}]]",
    )
    return "| " + " | ".join(_cell(c) for c in cells) + " |"


def render_note(day: date, collected: int, top: list[Scored], selected: str | None) -> str:
    lines = ["---", f"date: {day.isoformat()}", f"collected: {collected}"]
    if selected:
        lines.append(f"selected: {selected}")
    lines += ["---", f"# {day.isoformat()} 수집", ""]
    if not top:
        lines.append("기준을 통과한 항목이 없습니다.")
        return "\n".join(lines) + "\n"
    lines.append("| " + " | ".join(COLUMNS) + " |")
    lines.append("|" + "---|" * len(COLUMNS))
    lines += [_row(i, s, day) for i, s in enumerate(top, 1)]
    return "\n".join(lines) + "\n"


def parse_front(text: str) -> dict[str, str]:
    m = _FRONT_RE.match(text)
    if not m:
        return {}
    out = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def parse_rows(text: str) -> list[dict[str, str]]:
    """본문 첫 표를 머리글 이름 → 값 dict 목록으로."""
    rows, header = [], None
    for line in text.splitlines():
        if not line.startswith("|"):
            if header is not None:
                break
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if header is None:
            header = cells
        elif not all(set(c) <= set("-: ") for c in cells):
            rows.append(dict(zip(header, cells)))
    return rows


def note_path(vault: Path, day: date) -> Path:
    return vault / "수집" / f"{day.isoformat()}.md"


def selected_row(text: str) -> dict[str, str] | None:
    rows = parse_rows(text)
    sel = parse_front(text).get("selected")
    for r in rows:
        if r.get("id") == sel:
            return r
    return rows[0] if rows else None


def recent_history(vault: Path, today: date, days: int) -> tuple[frozenset[str], frozenset[str]]:
    """지난 N일 동안 선택된 글의 (링크, 도구 이름). 오늘 파일은 빼고 본다."""
    urls, topics = set(), set()
    for back in range(1, days + 1):
        path = note_path(vault, today - timedelta(days=back))
        if not path.exists():
            continue
        row = selected_row(path.read_text(encoding="utf-8"))
        if row:
            urls.add(row.get("링크", "").strip().rstrip("/").lower())
            topics |= topics_of(row.get("제목", ""))
    urls.discard("")
    return frozenset(urls), frozenset(topics)


def existing_selection(path: Path, top_ids: set[str]) -> str | None:
    """같은 날 다시 돌렸을 때 대시보드에서 바꾼 선택을 지킨다."""
    if not path.exists():
        return None
    sel = parse_front(path.read_text(encoding="utf-8")).get("selected")
    return sel if sel in top_ids else None


def with_selection(text: str, item_id: str) -> str:
    """노트 앞머리의 selected를 바꾼 새 글을 돌려준다 (없으면 date 줄 뒤에 넣는다)."""
    lines = text.split("\n")
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        return text
    end = lines.index("---", 1)
    body = [ln for ln in lines[1:end] if not ln.startswith("selected:")]
    return "\n".join(["---", *body, f"selected: {item_id}", *lines[end:]])


def candidate_ids(text: str, limit: int) -> list[str]:
    """선택된 글을 먼저, 그다음 순위대로 최대 limit개."""
    rows = [r.get("id", "") for r in parse_rows(text) if r.get("id")]
    sel = parse_front(text).get("selected")
    ordered = ([sel] if sel in rows else []) + [i for i in rows if i != sel]
    return ordered[:limit]
