"""완성본 만들기: 대본(필요하면) → 카드 → 영상. 앱 안에서 뒤에서 하나씩 돈다.

상태는 파일에만 둔다.
  out/날짜/.making     지금 하는 단계 (있으면 만드는 중)
  out/날짜/make_log.txt 마지막 실행 기록 (실패 이유 포함)
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path

log = logging.getLogger(__name__)

LOCK = ".making"
LOG = "make_log.txt"
VIDEO = "video_9x16.mp4"
NO_PUBLISH_MARK = "게시 금지"
STEP_LABELS = {"script": "대본", "cards": "카드", "video": "영상"}
STEP_TIMEOUT_SEC = 20 * 60

_lock = threading.Lock()


# ---------- 순수 함수 ----------

def script_item_id(script_text: str) -> str | None:
    """대본 앞머리의 id: 값."""
    lines = script_text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    for line in lines[1:]:
        if line.strip() == "---":
            break
        key, _, value = line.partition(":")
        if key.strip() == "id":
            return value.strip().strip('"') or None
    return None


def plan_steps(script_text: str | None, selected_id: str | None,
               script_mtime: float | None, video_mtime: float | None,
               force: bool = False) -> list[str]:
    """해야 할 단계. 대본이 없거나 다른 소재면 대본부터, 영상이 대본보다 오래됐으면 카드·영상."""
    if not script_text or (selected_id and script_item_id(script_text) != selected_id):
        return ["script", "cards", "video"]
    if force or video_mtime is None or (script_mtime is not None and video_mtime < script_mtime):
        return ["cards", "video"]
    return []


def step_command(step: str, root: Path, day: str) -> list[str]:
    py = sys.executable
    if step == "script":
        # 앱에서는 고른 글만: 다른 순위로 넘어가면 오래 걸리고 사람의 선택을 바꿔 버림
        return [py, "-m", "radar", "produce", "--root", str(root), "--date", day, "--only-selected"]
    if step == "cards":
        return [py, "-m", "radar.cards", day, "--root", str(root)]
    if step == "video":
        return [py, "-m", "radar.motion", day, "--root", str(root)]
    raise ValueError(f"모르는 단계: {step}")


def publish_block_reason(out_dir: Path, script_text: str | None,
                         selected_id: str | None) -> str | None:
    """게시를 막아야 하면 이유, 아니면 None."""
    if (out_dir / LOCK).exists():
        return "완성본을 만드는 중이에요. 끝난 뒤 게시하세요."
    if not (out_dir / VIDEO).is_file():
        return "영상이 아직 없어요."
    if not script_text or (selected_id and script_item_id(script_text) != selected_id):
        return "고른 소재의 대본·영상이 아직 없어요. 지금 영상은 다른 소재예요."
    meta = out_dir / "video_meta.txt"
    if meta.is_file() and NO_PUBLISH_MARK in meta.read_text(encoding="utf-8"):
        return "무음 미리보기 영상이라 게시할 수 없어요. 실제 음성으로 다시 만드세요."
    return None


def read_status(out_dir: Path) -> dict:
    lock, log_file = out_dir / LOCK, out_dir / LOG
    return {
        "making": lock.exists(),
        "step": lock.read_text(encoding="utf-8").strip() if lock.exists() else "",
        "log": log_file.read_text(encoding="utf-8")[-3000:] if log_file.is_file() else "",
    }


# ---------- 실행 ----------

def _paths(root: Path, day: str) -> tuple[Path, Path]:
    return root / "scripts" / f"{day}.md", root / "out" / day


def needed_steps(root: Path, day: str, selected_id: str | None, force: bool = False) -> list[str]:
    script, out_dir = _paths(root, day)
    video = out_dir / VIDEO
    return plan_steps(
        script.read_text(encoding="utf-8") if script.is_file() else None,
        selected_id,
        script.stat().st_mtime if script.is_file() else None,
        video.stat().st_mtime if video.is_file() else None,
        force,
    )


def explain(root: Path, day: str, selected_id: str | None) -> str:
    """needed_steps가 왜 그렇게 판단했는지 한 줄로(나중에 기록을 보고 원인을 찾게)."""
    script, out_dir = _paths(root, day)
    video = out_dir / VIDEO
    sid = script_item_id(script.read_text(encoding="utf-8")) if script.is_file() else None

    def when(p: Path) -> str:
        return datetime.fromtimestamp(p.stat().st_mtime).strftime("%m-%d %H:%M:%S") if p.is_file() else "없음"
    return f"대본 id {sid} / 선택 {selected_id} / 대본 {when(script)} / 영상 {when(video)}"


def run_steps(root: Path, day: str, steps: list[str], runner=subprocess.run) -> bool:
    """steps를 차례로 실행. 하나라도 실패하면 멈추고 False. 이미 만드는 중이면 바로 False."""
    _, out_dir = _paths(root, day)
    out_dir.mkdir(parents=True, exist_ok=True)
    lock = out_dir / LOCK
    with _lock:
        if lock.exists():
            return False
        lock.write_text("준비\n", encoding="utf-8")
    lines = [f"# {datetime.now():%Y-%m-%d %H:%M} 시작: {' → '.join(STEP_LABELS[s] for s in steps)}"]
    log_file = out_dir / LOG
    log_file.write_text("\n".join(lines) + "\n", encoding="utf-8")  # 만드는 동안 옛 기록이 보이지 않게
    ok = True
    try:
        for i, step in enumerate(steps, 1):
            lock.write_text(f"{i}/{len(steps)} {STEP_LABELS[step]}\n", encoding="utf-8")
            try:
                res = runner(step_command(step, root, day), cwd=root, capture_output=True,
                             text=True, timeout=STEP_TIMEOUT_SEC,
                             env={**os.environ, "PYTHONUNBUFFERED": "1"})  # 시간 초과 때도 출력이 남게
                code, tail = res.returncode, (res.stdout + res.stderr).strip()[-1500:]
            except subprocess.TimeoutExpired as exc:
                code, tail = -1, f"{exc}\n{_partial_output(exc)}".strip()[-1500:]
            except OSError as exc:
                code, tail = -1, str(exc)
            lines.append(f"- {STEP_LABELS[step]}: {'성공' if code == 0 else f'실패({code})'}")
            log_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
            if code == 0 and step == "script":
                _retire_captions(out_dir)
            if code != 0:
                lines.append("```\n" + tail + "\n```")
                ok = False
                break
    finally:
        lines.append(f"# {datetime.now():%H:%M} {'끝' if ok else '멈춤'}")
        (out_dir / LOG).write_text("\n".join(lines) + "\n", encoding="utf-8")
        lock.unlink(missing_ok=True)
    log.info("완성본 %s %s", day, "성공" if ok else "실패")
    return ok


def _partial_output(exc: subprocess.TimeoutExpired) -> str:
    """시간 초과 때도 그때까지 나온 출력을 남겨 어디서 멈췄는지 보이게 한다."""
    parts = []
    for chunk in (exc.stdout, exc.stderr):
        if isinstance(chunk, bytes):
            chunk = chunk.decode("utf-8", "replace")
        if chunk:
            parts.append(chunk)
    return "".join(parts)


def _retire_captions(out_dir: Path) -> None:
    """소재가 바뀌면 옛 캡션을 치워 새 영상 단계가 새 캡션을 쓰게 한다."""
    old = out_dir / "captions.md"
    if old.is_file():
        old.replace(out_dir / "captions.prev.md")


def start(root: Path, day: str, steps: list[str]) -> bool:
    """뒤에서 실행. 시작했으면 True."""
    if not steps or (root / "out" / day / LOCK).exists():
        return False
    threading.Thread(target=run_steps, args=(root, day, steps), daemon=True).start()
    return True


def clear_stale_lock(root: Path, day: str) -> None:
    """앱이 꺼지면서 남은 잠금 파일 지우기(앱 시작 때만 부름)."""
    (root / "out" / day / LOCK).unlink(missing_ok=True)
