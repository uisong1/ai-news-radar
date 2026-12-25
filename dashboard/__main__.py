"""python -m dashboard [--root 경로] [--sample] [--port 8765]"""

from __future__ import annotations

import argparse
import logging
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HOST = "127.0.0.1"  # 맥 로컬 전용. 밖에서 접속 못 하게 고정.
PULLED_FLAG = "RADAR_DASHBOARD_PULLED"
WATCH_INTERVAL_SEC = 30 * 60  # 앱을 며칠 켜 둬도 새 수집·새 코드를 받게(12-24·25는 앱이 켜진 채라 아무것도 안 만듦)


def _git_head(root: Path) -> str:
    res = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                         capture_output=True, text=True, timeout=10)
    return res.stdout.strip() if res.returncode == 0 else ""


def _restart() -> None:
    os.environ[PULLED_FLAG] = "1"
    os.execv(sys.executable, [sys.executable, "-m", "dashboard", *sys.argv[1:]])


def _git_pull(root: Path) -> bool:
    """git pull --ff-only. HEAD가 바뀌었으면 True."""
    before = _git_head(root)
    try:
        res = subprocess.run(["git", "-C", str(root), "pull", "--ff-only", "--quiet"],
                             capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(f"git pull 실패: {exc}")
        return False
    if res.returncode != 0:
        print(f"git pull 실패: {res.stderr.strip()[:300]}")
        return False
    return _git_head(root) != before


def any_making(root: Path) -> bool:
    """어느 날짜든 완성본을 만드는 중인지(잠금 파일)."""
    out = root / "out"
    return out.is_dir() and any(out.glob("*/.making"))


def watch_once(root: Path, pull=_git_pull, restart=_restart) -> str:
    """주기 점검 한 번: 만드는 중이면 건너뛰고, 아니면 pull해서 바뀌었으면 다시 시작(시작할 때 오늘 것을 만든다)."""
    if any_making(root):
        return "making"
    if pull(root):
        print("새 수집·코드를 받아서 다시 시작해요")
        restart()
        return "restarted"
    return "same"


def _watch_forever(root: Path) -> None:
    import time
    while True:
        time.sleep(WATCH_INTERVAL_SEC)
        try:
            watch_once(root)
        except Exception as exc:  # 점검이 실패해도 앱은 계속
            print(f"주기 점검 실패: {exc}")


def _pull_and_restart_if_changed(root: Path) -> None:
    """앱 코드를 불러오기 전에 git pull. 코드가 바뀌었으면 새 코드로 다시 시작한다.
    (불러온 뒤에 pull하면 메모리엔 옛 코드가 남아 새 화면과 어긋남)"""
    if os.environ.get(PULLED_FLAG) or not (root / ".git").exists():
        return
    before = _git_head(root)
    try:
        res = subprocess.run(["git", "-C", str(root), "pull", "--ff-only", "--quiet"],
                             capture_output=True, text=True, timeout=60)
        print("git pull 완료" if res.returncode == 0 else f"git pull 실패: {res.stderr.strip()[:300]}")
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(f"git pull 실패: {exc}")
        return
    if _git_head(root) != before:
        print("새 코드를 받아서 다시 시작해요")
        _restart()


def _prepare_latest(root: Path) -> None:
    """가장 최근 날짜의 완성본이 없거나 낡았으면 뒤에서 만들기 시작(git pull은 그 전에 끝남)."""
    from . import make, vault
    from .app import _dates

    dates = _dates(root)
    if not dates:
        return
    day = dates[0]
    make.clear_stale_lock(root, day)
    queue_file = root / "vault" / "수집" / f"{day}.md"
    queue = vault.parse_queue(queue_file.read_text(encoding="utf-8"), day)
    steps = make.needed_steps(root, day, queue.selected_id)
    print(f"{day} 판단: {make.explain(root, day, queue.selected_id)} → {', '.join(steps) or '할 일 없음'}")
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

    if not args.sample and not args.no_make:
        _pull_and_restart_if_changed(root.resolve())
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    import uvicorn

    from .app import create_app

    if not args.sample and not args.no_make:
        _prepare_latest(root.resolve())
        if (root / ".git").exists():
            import threading
            threading.Thread(target=_watch_forever, args=(root.resolve(),), daemon=True).start()
    print(f"대시보드: http://{HOST}:{args.port}  (데이터: {root.resolve()})")
    uvicorn.run(create_app(root), host=HOST, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
