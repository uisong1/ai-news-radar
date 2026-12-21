import subprocess
from pathlib import Path

from dashboard import make

SCRIPT = "---\ndate: 2026-12-18\nid: hn-1\ntitle: \"x\"\n---\n\n## 카드 1\n문구\n"


def test_script_item_id_reads_front_matter():
    assert make.script_item_id(SCRIPT) == "hn-1"
    assert make.script_item_id("## 카드 1\nid: hn-1") is None


def test_plan_steps_no_script_needs_everything():
    assert make.plan_steps(None, "hn-1", None, None) == ["script", "cards", "video"]


def test_plan_steps_other_topic_needs_new_script():
    assert make.plan_steps(SCRIPT, "yt-9", 1.0, 2.0) == ["script", "cards", "video"]


def test_plan_steps_video_missing_or_older_than_script():
    assert make.plan_steps(SCRIPT, "hn-1", 5.0, None) == ["cards", "video"]
    assert make.plan_steps(SCRIPT, "hn-1", 5.0, 4.0) == ["cards", "video"]


def test_plan_steps_up_to_date_does_nothing_unless_forced():
    assert make.plan_steps(SCRIPT, "hn-1", 5.0, 6.0) == []
    assert make.plan_steps(SCRIPT, "hn-1", 5.0, 6.0, force=True) == ["cards", "video"]


def test_step_command_uses_radar_modules(tmp_path):
    assert make.step_command("script", tmp_path, "2026-12-18")[2:4] == ["radar", "produce"]
    assert make.step_command("cards", tmp_path, "2026-12-18")[2] == "radar.cards"
    assert make.step_command("video", tmp_path, "2026-12-18")[2] == "radar.motion"


def _out(tmp_path: Path) -> Path:
    out = tmp_path / "out" / "2026-12-18"
    out.mkdir(parents=True)
    return out


def test_publish_blocked_without_video(tmp_path):
    assert "영상" in make.publish_block_reason(_out(tmp_path), SCRIPT, "hn-1")


def test_publish_blocked_for_silent_preview(tmp_path):
    out = _out(tmp_path)
    (out / "video_9x16.mp4").write_bytes(b"x")
    (out / "video_meta.txt").write_text("tts: silent\n주의: 무음 미리보기. 게시 금지\n", encoding="utf-8")
    assert "무음" in make.publish_block_reason(out, SCRIPT, "hn-1")


def test_publish_blocked_when_video_is_for_other_topic(tmp_path):
    out = _out(tmp_path)
    (out / "video_9x16.mp4").write_bytes(b"x")
    assert "다른 소재" in make.publish_block_reason(out, SCRIPT, "yt-9")
    assert make.publish_block_reason(out, SCRIPT, "hn-1") is None


def test_publish_blocked_while_making(tmp_path):
    out = _out(tmp_path)
    (out / "video_9x16.mp4").write_bytes(b"x")
    (out / make.LOCK).write_text("1/2 카드", encoding="utf-8")
    assert "만드는 중" in make.publish_block_reason(out, SCRIPT, "hn-1")


def _fake_runner(codes):
    calls = []

    def run(cmd, **kwargs):
        calls.append(cmd[2])
        return subprocess.CompletedProcess(cmd, codes.get(cmd[2], 0), "out", "err")
    return run, calls


def test_run_steps_stops_at_failure_and_logs(tmp_path):
    run, calls = _fake_runner({"radar.cards": 1})
    ok = make.run_steps(tmp_path, "2026-12-18", ["cards", "video"], runner=run)
    out = tmp_path / "out" / "2026-12-18"
    assert not ok and calls == ["radar.cards"]
    assert "카드: 실패(1)" in (out / make.LOG).read_text(encoding="utf-8")
    assert not (out / make.LOCK).exists()


def test_run_steps_new_script_retires_old_captions(tmp_path):
    out = _out(tmp_path)
    (out / "captions.md").write_text("옛 캡션", encoding="utf-8")
    run, calls = _fake_runner({})
    assert make.run_steps(tmp_path, "2026-12-18", ["script", "cards", "video"], runner=run)
    assert calls == ["radar", "radar.cards", "radar.motion"]
    assert not (out / "captions.md").exists() and (out / "captions.prev.md").exists()


def test_run_steps_refuses_when_locked(tmp_path):
    out = _out(tmp_path)
    (out / make.LOCK).write_text("1/2", encoding="utf-8")
    run, calls = _fake_runner({})
    assert not make.run_steps(tmp_path, "2026-12-18", ["cards"], runner=run)
    assert calls == []


def test_read_status(tmp_path):
    out = _out(tmp_path)
    assert make.read_status(out) == {"making": False, "step": "", "log": ""}
    (out / make.LOCK).write_text("2/3 카드\n", encoding="utf-8")
    assert make.read_status(out)["step"] == "2/3 카드"


def test_run_steps_timeout_keeps_partial_output(tmp_path):
    import subprocess

    def run(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, 1200, output=b"[analyze] gemini 429, 60s wait\n", stderr=None)

    assert not make.run_steps(tmp_path, "2026-12-18", ["script"], runner=run)
    log_text = (tmp_path / "out" / "2026-12-18" / "make_log.txt").read_text(encoding="utf-8")
    assert "timed out" in log_text and "gemini 429" in log_text


def test_app_script_step_tries_only_the_chosen_item(tmp_path):
    assert make.step_command("script", tmp_path, "2026-12-20")[-1] == "--only-selected"


def test_explain_shows_ids_and_times(tmp_path):
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "2026-12-20.md").write_text("---\nid: hn-1\n---\n", encoding="utf-8")
    text = make.explain(tmp_path, "2026-12-20", "hn-2")
    assert "대본 id hn-1" in text and "선택 hn-2" in text and "영상 없음" in text


def test_log_is_replaced_when_making_starts(tmp_path):
    out = tmp_path / "out" / "2026-12-18"
    out.mkdir(parents=True)
    (out / "make_log.txt").write_text("# 옛 실패 기록\n", encoding="utf-8")
    seen = []

    def run(cmd, **kw):
        seen.append((out / "make_log.txt").read_text(encoding="utf-8"))
        return type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})()

    make.run_steps(tmp_path, "2026-12-18", ["cards"], runner=run)
    assert "옛 실패 기록" not in seen[0] and "시작: 카드" in seen[0]
