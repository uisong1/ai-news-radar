"""고른 플랫폼을 차례로 올리고 out/날짜/publish_log.md에 남긴다.

- 이미 성공한 플랫폼은 건너뛴다(중복 게시 방지).
- 하나가 실패해도 나머지는 계속한다.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Callable

from . import instagram, tiktok, tokens, x, youtube
from .base import PLATFORMS, Post, PublishError, PublishResult

log = logging.getLogger(__name__)
LOG_NAME = "publish_log.md"
_OK_RE = re.compile(r"^- (\S+): ✓", re.MULTILINE)

Uploader = Callable[[Post], str]


_ITEM_RE = re.compile(r"^- 소재: (\S+)", re.MULTILINE)


def already_published(log_text: str, item_id: str | None = None) -> set[str]:
    """실제 게시에 성공한 플랫폼(시험 기록 줄은 ✓가 없어서 안 잡힌다).
    item_id를 주면 그 소재로 올린 기록만 센다(소재를 바꾼 뒤엔 다시 올릴 수 있게)."""
    done: set[str] = set()
    for section in re.split(r"^## ", log_text, flags=re.MULTILINE):
        found = _ITEM_RE.search(section)
        if item_id is not None and found and found.group(1) != item_id:
            continue
        done |= {p for p in _OK_RE.findall(section) if p in PLATFORMS}
    return done


def log_entry(results: list[PublishResult], skipped: list[str], item_id: str | None,
              privacy: dict[str, str], now: datetime) -> str:
    lines = [f"## {now:%Y-%m-%d %H:%M} 게시", "", f"- 소재: {item_id or '없음'}"]
    for r in results:
        mark = f"✓ {privacy.get(r.platform, '')} {r.url}" if r.ok else f"✗ {r.error}"
        lines.append(f"- {r.platform}: {mark}".rstrip())
    for p in skipped:
        lines.append(f"- {p}: 이미 게시됨, 건너뜀")
    return "\n".join(lines) + "\n\n"


def default_uploaders() -> dict[str, Uploader]:
    return {
        "YouTube": lambda post: youtube.upload(post, tokens.access_token("YouTube")),
        "인스타": lambda post: instagram.upload(post, tokens.load().get("인스타") or {}),
        "틱톡": lambda post: tiktok.upload(post, tokens.access_token("틱톡")),
        "X": lambda post: x.upload(post, tokens.access_token("X")),
    }


def run(out_dir: Path, posts: dict[str, Post], item_id: str | None,
        uploaders: dict[str, Uploader] | None = None, now: datetime | None = None
        ) -> list[PublishResult]:
    uploaders = uploaders or default_uploaders()
    log_path = out_dir / LOG_NAME
    old = log_path.read_text(encoding="utf-8") if log_path.is_file() else ""
    done = already_published(old, item_id)
    results, skipped = [], []
    for platform in [p for p in PLATFORMS if p in posts]:
        if platform in done:
            skipped.append(platform)
            continue
        try:
            url = uploaders[platform](posts[platform])
            results.append(PublishResult(platform, True, url=url))
        except PublishError as exc:
            results.append(PublishResult(platform, False, error=str(exc)))
        except Exception as exc:  # 네트워크 등 예상 못 한 실패도 나머지는 계속
            log.exception("%s 게시 중 오류", platform)
            results.append(PublishResult(platform, False, error=f"{type(exc).__name__}: {exc}"[:300]))
    privacy = {p: posts[p].privacy for p in posts}
    entry = log_entry(results, skipped, item_id, privacy, now or datetime.now())
    log_path.write_text(old + entry, encoding="utf-8")
    return results
