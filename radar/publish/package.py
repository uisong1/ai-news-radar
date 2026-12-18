"""out/날짜/의 완성본(영상·captions.md)과 대본 제목으로 플랫폼별 Post를 만든다."""

from __future__ import annotations

from pathlib import Path

from .base import PLATFORMS, Post, PublishError


def parse_captions(text: str) -> dict[str, str]:
    """`## YouTube` / `## 인스타` / `## 틱톡` / `## X` 절."""
    out: dict[str, list[str]] = {}
    current = None
    for line in text.splitlines():
        head = line[3:].strip() if line.startswith("## ") else None
        if head is not None:
            current = head if head in PLATFORMS else None
            if current:
                out[current] = []
        elif current:
            out[current].append(line)
    return {p: "\n".join(lines).strip() for p, lines in out.items()}


def script_front(text: str) -> dict[str, str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    front = {}
    for line in lines[1:]:
        if line.strip() == "---":
            break
        key, sep, value = line.partition(":")
        if sep:
            front[key.strip()] = value.strip().strip('"')
    return front


def build_posts(root: Path, day: str, privacy: dict[str, str],
                options: dict[str, dict] | None = None) -> tuple[dict[str, Post], str | None]:
    out_dir = root / "out" / day
    caps_file, script_file = out_dir / "captions.md", root / "scripts" / f"{day}.md"
    if not caps_file.is_file():
        raise PublishError("captions.md가 없어요")
    captions = parse_captions(caps_file.read_text(encoding="utf-8"))
    front = script_front(script_file.read_text(encoding="utf-8")) if script_file.is_file() else {}
    posts = {}
    for platform, level in privacy.items():
        caption = captions.get(platform, "").strip()
        if not caption:
            raise PublishError(f"{platform} 캡션이 비어 있어요")
        posts[platform] = Post(out_dir / "video_9x16.mp4", front.get("title", ""), caption, level,
                               dict((options or {}).get(platform, {})))
    return posts, front.get("id")
