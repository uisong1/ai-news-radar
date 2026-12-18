"""vault/·out/ 파일을 읽고 쓰는 순수 함수 모음.

파일 모양은 docs/plans/p8-app.plan.md 2장(파이프라인과 공유하는 약속)을 따른다.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime

PLATFORMS = ("YouTube", "인스타", "틱톡", "X")
PRIVACY_OPTIONS = ("private", "unlisted", "public")
PRIVACY_LABELS = {"private": "비공개", "unlisted": "일부 공개", "public": "공개"}
HUMAN_LINE_MAX = 200

_FRONTMATTER_RE = re.compile(r"\A---\n(.*?)\n---\n?", re.DOTALL)


# ---------- 앞머리(frontmatter) ----------

def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """`key: value` 한 줄짜리 YAML 앞머리만 읽는다(외부 라이브러리 없이)."""
    match = _FRONTMATTER_RE.match(text)
    if not match:
        return {}, text
    meta: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" not in line or line.lstrip().startswith("#"):
            continue
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip().strip('"').strip("'")
    return meta, text[match.end():]


def set_frontmatter_value(text: str, key: str, value: str) -> str:
    """앞머리의 key 값을 바꾼 새 텍스트를 돌려준다. 없으면 추가한다."""
    match = _FRONTMATTER_RE.match(text)
    if not match:
        return f"---\n{key}: {value}\n---\n{text}"
    lines = match.group(1).splitlines()
    replaced = False
    new_lines = []
    for line in lines:
        if not replaced and line.split(":", 1)[0].strip() == key:
            new_lines.append(f"{key}: {value}")
            replaced = True
        else:
            new_lines.append(line)
    if not replaced:
        new_lines.append(f"{key}: {value}")
    head = "---\n" + "\n".join(new_lines) + "\n---\n"
    return head + text[match.end():]


# ---------- 후보 표 ----------

def _split_row(line: str) -> list[str]:
    cells = line.strip().strip("|").split("|")
    return [c.strip() for c in cells]


def _is_separator(cells: list[str]) -> bool:
    return all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c)


def parse_table(body: str) -> list[dict[str, str]]:
    """본문에서 첫 md 표를 찾아 머리글 이름을 키로 한 행 목록을 돌려준다."""
    lines = body.splitlines()
    for i, line in enumerate(lines):
        if not line.strip().startswith("|") or i + 1 >= len(lines):
            continue
        header = _split_row(line)
        sep = _split_row(lines[i + 1])
        if not _is_separator(sep):
            continue
        rows = []
        for row_line in lines[i + 2:]:
            if not row_line.strip().startswith("|"):
                break
            cells = _split_row(row_line)
            cells += [""] * (len(header) - len(cells))
            rows.append(dict(zip(header, cells)))
        return rows
    return []


@dataclass(frozen=True)
class Candidate:
    rank: str
    item_id: str
    platform: str
    title: str
    link: str
    extra: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Queue:
    date: str
    meta: dict[str, str]
    candidates: tuple[Candidate, ...]
    selected_id: str | None


_CORE_COLUMNS = {"순위", "id", "플랫폼", "제목", "링크"}


def parse_queue(text: str, date: str) -> Queue:
    """수집 md를 읽는다. id·제목이 없는 행은 버린다. selected가 없으면 1위."""
    meta, body = parse_frontmatter(text)
    candidates = []
    for row in parse_table(body):
        item_id = row.get("id", "")
        title = row.get("제목", "")
        if not item_id or not title:
            continue
        link = row.get("링크", "")
        if not link.startswith(("http://", "https://")):
            link = ""
        extra = {k: v for k, v in row.items() if k not in _CORE_COLUMNS and v}
        candidates.append(Candidate(
            rank=row.get("순위", ""), item_id=item_id,
            platform=row.get("플랫폼", ""), title=title, link=link, extra=extra,
        ))
    ids = {c.item_id for c in candidates}
    selected = meta.get("selected") or None
    if selected not in ids:
        selected = candidates[0].item_id if candidates else None
    return Queue(date=date, meta=meta, candidates=tuple(candidates), selected_id=selected)


# ---------- 캡션 ----------

def parse_captions(text: str) -> dict[str, str]:
    """`## 플랫폼` 절로 나눈다. 모르는 절은 버리고, 없는 플랫폼은 빈 문자열."""
    result = {p: "" for p in PLATFORMS}
    current: str | None = None
    buf: list[str] = []

    def flush() -> None:
        if current is not None:
            result[current] = "\n".join(buf).strip()

    for line in text.splitlines():
        heading = re.match(r"^##\s+(.+?)\s*$", line)
        if heading:
            flush()
            name = heading.group(1)
            current = name if name in result else None
            buf = []
        elif current is not None:
            buf.append(line)
    flush()
    return result


def render_captions(captions: dict[str, str]) -> str:
    parts = [f"## {p}\n\n{captions.get(p, '').strip()}\n" for p in PLATFORMS]
    return "\n".join(parts)


# ---------- 시험 게시 ----------

@dataclass(frozen=True)
class PublishRequest:
    platforms: tuple[str, ...]
    privacy: dict[str, str]
    consent: bool


def validate_publish(req: PublishRequest, tiktok_levels: tuple[str, ...] = ()) -> list[str]:
    """게시 전 확인. 오류 문구 목록(비면 통과). 실제 게시 때 틱톡은 creator_info 값(tiktok_levels)을 받는다."""
    errors = []
    if not req.platforms:
        errors.append("게시할 플랫폼을 하나 이상 고르세요.")
    for p in req.platforms:
        if p not in PLATFORMS:
            errors.append(f"모르는 플랫폼: {p}")
        elif p == "틱톡" and tiktok_levels:
            continue  # 틱톡 공개 범위는 tiktok_form.parse가 확인
        elif req.privacy.get(p) not in PRIVACY_OPTIONS:
            errors.append(f"{p} 공개 범위를 고르세요.")
    if not req.consent:
        errors.append("내용을 확인했고 게시에 동의한다는 칸을 체크하세요.")
    return errors


def publish_log_entry(req: PublishRequest, item_id: str | None, now: datetime) -> str:
    """publish_log.md에 붙일 한 덩어리. 실제 업로드는 하지 않았다고 적는다."""
    lines = [f"## {now.strftime('%Y-%m-%d %H:%M')} 시험 게시(업로드 안 함)", ""]
    lines.append(f"- 소재: {item_id or '없음'}")
    for p in req.platforms:
        lines.append(f"- {p}: {PRIVACY_LABELS[req.privacy[p]]}")
    lines.append("")
    return "\n".join(lines)


def clean_human_line(value: str) -> str:
    """한 줄로 줄이고 길이를 자른다."""
    single = " ".join(value.split())
    return single[:HUMAN_LINE_MAX]
