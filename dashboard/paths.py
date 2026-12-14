"""경로 검사. 날짜·파일 이름을 검사하고 루트 밖으로 나가는 경로를 막는다."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ITEM_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
SERVABLE_SUFFIXES = {".mp4", ".png", ".jpg", ".jpeg", ".webp"}


def is_valid_date(value: str) -> bool:
    if not DATE_RE.match(value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def is_valid_item_id(value: str) -> bool:
    return bool(ITEM_ID_RE.match(value))


def safe_join(root: Path, *parts: str) -> Path:
    """root 아래 경로를 돌려준다. 밖으로 나가면 ValueError."""
    base = root.resolve()
    target = base.joinpath(*parts).resolve()
    if target != base and base not in target.parents:
        raise ValueError(f"루트 밖 경로: {'/'.join(parts)}")
    return target


def servable_file(out_dir: Path, rel: str) -> Path:
    """out/날짜/ 아래 미디어 파일만 허용한다."""
    if not rel or rel.startswith("/") or "\\" in rel:
        raise ValueError("잘못된 파일 이름")
    target = safe_join(out_dir, *rel.split("/"))
    if target.suffix.lower() not in SERVABLE_SUFFIXES:
        raise ValueError("허용하지 않는 파일 형식")
    return target
