"""python -m dashboard [--root 경로] [--sample] [--port 8765]"""

from __future__ import annotations

import argparse
import logging
import os
import shutil
import tempfile
from pathlib import Path

HOST = "127.0.0.1"  # 맥 로컬 전용. 밖에서 접속 못 하게 고정.


def main() -> None:
    parser = argparse.ArgumentParser(description="오늘의 AI 한 장 대시보드")
    parser.add_argument("--root", help="vault/·out/가 있는 폴더 (기본: RADAR_ROOT 또는 레포 루트)")
    parser.add_argument("--sample", action="store_true", help="예시 데이터로 열기")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    if args.sample:
        # 예시 데이터는 임시 폴더에 복사해서 연다(레포 파일이 바뀌지 않게).
        root = Path(tempfile.mkdtemp(prefix="radar-sample-"))
        shutil.copytree(Path(__file__).parent / "sample", root, dirs_exist_ok=True)
    else:
        root = Path(args.root or os.environ.get("RADAR_ROOT") or Path(__file__).parent.parent)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    import uvicorn

    from .app import create_app

    print(f"대시보드: http://{HOST}:{args.port}  (데이터: {root.resolve()})")
    uvicorn.run(create_app(root), host=HOST, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
