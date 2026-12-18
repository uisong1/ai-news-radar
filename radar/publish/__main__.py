"""python -m radar.publish 날짜 --platform YouTube=private ... (맥에서 손으로 게시할 때)

앱(P8) 게시 버튼과 같은 코드를 쓴다. 실제로 올라가니 확인한 영상에만 쓴다.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from .base import PLATFORMS
from .package import build_posts
from .runner import run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="완성본을 플랫폼에 게시(사람이 확인한 뒤에만)")
    parser.add_argument("day", help="YYYY-MM-DD")
    parser.add_argument("--root", default=".")
    parser.add_argument("--platform", action="append", required=True,
                        help="플랫폼=공개범위, 예: YouTube=private 틱톡=private 인스타=public X=public")
    parser.add_argument("--yes", action="store_true", help="영상·캡션을 직접 확인했고 게시에 동의")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if not args.yes:
        print("[중단] 영상·캡션을 확인했다면 --yes 를 붙이세요.", file=sys.stderr)
        return 1
    privacy = dict(p.split("=", 1) for p in args.platform if "=" in p)
    unknown = [p for p in privacy if p not in PLATFORMS]
    if unknown or not privacy:
        print(f"[오류] 플랫폼은 {', '.join(PLATFORMS)} 중에서: {unknown}", file=sys.stderr)
        return 1
    root = Path(args.root)
    posts, item_id = build_posts(root, args.day, privacy)
    results = run(root / "out" / args.day, posts, item_id)
    for r in results:
        print(f"{r.platform}: {'✓ ' + r.url if r.ok else '✗ ' + r.error}")
    return 0 if all(r.ok for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
