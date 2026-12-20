"""python -m dashboard [--root 경로] [--sample] [--port 8765]"""

from __future__ import annotations

import argparse
import logging
import os
import shutil
import sys
import tempfile
from pathlib import Path

HOST = "127.0.0.1"  # 맥 로컬 전용. 밖에서 접속 못 하게 고정.


def _prepare_latest(root: Path) -> None:
    """git pull 후 가장 최근 날짜의 완성본이 없거나 낡았으면 뒤에서 만들기 시작."""
    from . import make, vault
    from .app import _dates

    print(make.git_pull(root))
    dates = _dates(root)
    if not dates:
        return
    day = dates[0]
    make.clear_stale_lock(root, day)
    queue_file = root / "vault" / "수집" / f"{day}.md"
    queue = vault.parse_queue(queue_file.read_text(encoding="utf-8"), day)
    steps = make.needed_steps(root, day, queue.selected_id)
    if make.start(root, day, steps):
        print(f"{day} 완성본 만들기 시작: {', '.join(steps)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="오늘의 AI 한 장 대시보드")
    parser.add_argument("--root", help="vault/·out/가 있는 폴더 (기본: RADAR_ROOT 또는 레포 루트)")
    parser.add_argument("--sample", action="store_true", help="예시 데이터로 열기")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-make", action="store_true",
                        help="열 때 git pull·완성본 자동 만들기를 하지 않음")
    args = parser.parse_args()
    # nohup·파일로 돌릴 때도 로그가 바로 보이게(기본은 버퍼에 쌓임)
    sys.stdout.reconfigure(line_buffering=True)
    sys.stderr.reconfigure(line_buffering=True)

    if args.sample:
        # 예시 데이터는 임시 폴더에 복사해서 연다(레포 파일이 바뀌지 않게).
        root = Path(tempfile.mkdtemp(prefix="radar-sample-"))
        shutil.copytree(Path(__file__).parent / "sample", root, dirs_exist_ok=True)
    else:
        root = Path(args.root or os.environ.get("RADAR_ROOT") or Path(__file__).parent.parent)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    import uvicorn

    from .app import create_app

    if not args.sample and not args.no_make:
        _prepare_latest(root.resolve())
    print(f"대시보드: http://{HOST}:{args.port}  (데이터: {root.resolve()})")
    uvicorn.run(create_app(root), host=HOST, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
