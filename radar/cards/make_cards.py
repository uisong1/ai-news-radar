"""P5 CLI: scripts/날짜.md → out/날짜/card_01.png …

    python -m radar.cards 2027-01-11 [--root .] [--variant light|dark|blue]
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from . import style
from .layout import check_policy, parse_script, pick_variant

log = logging.getLogger(__name__)
VARIANT_FILE = "card_variant.txt"


def previous_variant(out_root: Path, day: str) -> str | None:
    """오늘보다 앞선 가장 최근 편의 레이아웃 변형."""
    if not out_root.is_dir():
        return None
    for d in sorted((p for p in out_root.iterdir() if p.is_dir() and p.name < day), reverse=True):
        f = d / VARIANT_FILE
        if f.is_file():
            return f.read_text(encoding="utf-8").strip()
    return None


def _resolve(root: Path, rel: str) -> Path | None:
    path = (root / rel).resolve()
    if root.resolve() not in path.parents:
        return None
    return path if path.is_file() else None


def make_cards(root: Path, day: str, variant: str | None = None) -> list[Path]:
    from .render import render_card  # Pillow는 실제로 그릴 때만 필요

    script_path = root / "scripts" / f"{day}.md"
    script = parse_script(script_path.read_text(encoding="utf-8"))
    problems = check_policy(script, lambda rel: _resolve(root, rel) is not None)
    if problems:
        raise ValueError("카드를 만들지 않음: " + "; ".join(problems))
    out_dir = root / "out" / day
    out_dir.mkdir(parents=True, exist_ok=True)
    chosen = variant or pick_variant(style.VARIANT_ORDER, previous_variant(root / "out", day))
    paths = []
    for card in script.cards:
        image = _resolve(root, card.image) if card.image else None
        img = render_card(card, len(script.cards), chosen, script.sources, image)
        path = out_dir / f"card_{card.number:02d}.png"
        img.save(path)
        paths.append(path)
    (out_dir / VARIANT_FILE).write_text(chosen + "\n", encoding="utf-8")
    log.info("카드 %d장 (%s) → %s", len(paths), chosen, out_dir)
    return paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="대본 → 카드 PNG")
    parser.add_argument("day", help="YYYY-MM-DD")
    parser.add_argument("--root", default=".")
    parser.add_argument("--variant", choices=style.VARIANT_ORDER)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        make_cards(Path(args.root), args.day, args.variant)
    except (OSError, ValueError) as exc:
        log.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
